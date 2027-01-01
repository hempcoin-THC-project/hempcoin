#include <rpc/contract_util.h>
#include <rpc/util.h>
#include <chainparams.h>
#include <util/chaintype.h>
#include <util/strencodings.h>
#include <util/string.h>
#include <common/args.h>
#include <common/system.h>
#include <key_io.h>
#include <rpc/server.h>
#include <txdb.h>

UniValue executionResultToJSON(const dev::eth::ExecutionResult& exRes)
{
    UniValue result(UniValue::VOBJ);
    result.pushKV("gasUsed", CAmount(exRes.gasUsed));
    std::stringstream ss;
    ss << exRes.excepted;
    result.pushKV("excepted", ss.str());
    result.pushKV("newAddress", exRes.newAddress.hex());
    result.pushKV("output", HexStr(exRes.output));
    result.pushKV("codeDeposit", static_cast<int32_t>(exRes.codeDeposit));
    result.pushKV("gasRefunded", CAmount(exRes.gasRefunded));
    result.pushKV("depositSize", static_cast<int32_t>(exRes.depositSize));
    result.pushKV("gasForDeposit", CAmount(exRes.gasForDeposit));
    result.pushKV("exceptedMessage", exceptedMessage(exRes.excepted, exRes.output));
    return result;
}

UniValue transactionReceiptToJSON(const QtumTransactionReceipt& txRec)
{
    UniValue result(UniValue::VOBJ);
    result.pushKV("stateRoot", txRec.stateRoot().hex());
    result.pushKV("utxoRoot", txRec.utxoRoot().hex());
    result.pushKV("gasUsed", CAmount(txRec.cumulativeGasUsed()));
    result.pushKV("bloom", txRec.bloom().hex());
    UniValue createdContracts(UniValue::VARR);
    for (const auto& item : txRec.createdContracts()) {
        UniValue contractItem(UniValue::VOBJ);
        contractItem.pushKV("address", item.first.hex());
        contractItem.pushKV("code", HexStr(item.second));
        createdContracts.push_back(contractItem);
    }
    result.pushKV("createdContracts", createdContracts);
    UniValue destructedContracts(UniValue::VARR);
    for (const dev::Address& contract : txRec.destructedContracts()) {
        destructedContracts.push_back(contract.hex());
    }
    result.pushKV("destructedContracts", destructedContracts);
    UniValue logEntries(UniValue::VARR);
    dev::eth::LogEntries logs = txRec.log();
    for(dev::eth::LogEntry log : logs){
        UniValue logEntrie(UniValue::VOBJ);
        logEntrie.pushKV("address", log.address.hex());
        UniValue topics(UniValue::VARR);
        for(dev::h256 l : log.topics){
            topics.push_back(l.hex());
        }
        logEntrie.pushKV("topics", topics);
        logEntrie.pushKV("data", HexStr(log.data));
        logEntries.push_back(logEntrie);
    }
    result.pushKV("log", logEntries);
    return result;
}

std::string NormalizeThcName(const std::string& input)
{
    std::string n = ToLower(util::TrimString(input));
    if (n.size() > 4 && n.compare(n.size() - 4, 4, ".thc") == 0) n.resize(n.size() - 4);
    // Same rule as the contract: 3 to 32 characters, a to z, 0 to 9, single hyphens inside.
    if (n.size() < 3 || n.size() > 32) return "";
    for (size_t i = 0; i < n.size(); ++i) {
        const char c = n[i];
        const bool ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
                        (c == '-' && i > 0 && i + 1 < n.size() && n[i - 1] != '-');
        if (!ok) return "";
    }
    return n;
}

std::string ThcNamesRegistry()
{
    // The network's names registry. Seedling: created by the owner's wallet (Set Up THC Names) in block 58,201 on Jan 1 2027.
    // Mainnet: empty until its registry is created after launch. -thcnamesregistry still overrides both.
    std::string def;
    if (Params().GetChainType() == ChainType::TESTNET) def = "faba24537c7368b44eb7af33cd99b8926645838a";
    std::string r = ToLower(gArgs.GetArg("-thcnamesregistry", def));
    if (r.size() == 42 && r.compare(0, 2, "0x") == 0) r = r.substr(2);
    if (r.size() != 40 || !IsHex(r)) return "";
    return r;
}

static uint64_t AbiWord64(const std::vector<unsigned char>& out, size_t word)
{
    uint64_t v = 0;
    const size_t end = (word + 1) * 32;
    if (out.size() < end) return 0;
    for (size_t i = end - 8; i < end; ++i) v = (v << 8) | out[i];
    return v;
}

UniValue ResolveThcName(const std::string& input, ChainstateManager& chainman, const std::string& registryOverride)
{
    UniValue r(UniValue::VOBJ);
    const std::string name = NormalizeThcName(input);
    r.pushKV("name", name.empty() ? input : name + ".thc");
    if (name.empty()) { r.pushKV("status", "invalid"); return r; }
    std::string reg = registryOverride.empty() ? ThcNamesRegistry() : ToLower(registryOverride);
    if (reg.size() == 42 && reg.compare(0, 2, "0x") == 0) reg = reg.substr(2);
    if (reg.size() != 40 || !IsHex(reg)) { r.pushKV("status", "no_registry"); return r; }
    r.pushKV("registry", reg);

    // resolve(string): selector, offset 0x20, length, the name padded to 32 bytes.
    std::vector<unsigned char> data = ParseHex("461a4478");
    std::vector<unsigned char> word(32, 0);
    word[31] = 0x20; data.insert(data.end(), word.begin(), word.end());
    std::fill(word.begin(), word.end(), 0); word[31] = (unsigned char)name.size(); data.insert(data.end(), word.begin(), word.end());
    std::vector<unsigned char> body(name.begin(), name.end()); body.resize(32, 0); data.insert(data.end(), body.begin(), body.end());

    std::vector<unsigned char> out;
    int64_t tipTime = 0;
    {
        LOCK(cs_main);
        CChain& chain = chainman.ActiveChain();
        dev::Address account(reg);
        if (!globalState->addressInUse(account)) { r.pushKV("status", "no_registry"); return r; }
        TemporaryState ts(globalState);
        std::vector<ResultExecute> res = CallContract(account, data, chainman.ActiveChainstate(), chain.Height(), dev::Address(), 0, 0);
        if (res.empty() || res[0].execRes.excepted != dev::eth::TransactionException::None) { r.pushKV("status", "invalid"); return r; }
        out = res[0].execRes.output;
        tipTime = chain.Tip()->GetMedianTimePast();
    }
    // (bytes target, address owner, uint64 expires, uint64 registered)
    if (out.size() < 160) { r.pushKV("status", "invalid"); return r; }
    const uint64_t off = AbiWord64(out, 0);
    const uint64_t expires = AbiWord64(out, 2), registered = AbiWord64(out, 3);
    const std::string owner = HexStr(std::span<const unsigned char>(out.data() + 44, 20));
    std::vector<unsigned char> target;
    if (off + 32 <= out.size()) {
        const uint64_t len = AbiWord64(out, off / 32);
        if (off + 32 + len <= out.size()) target.assign(out.begin() + off + 32, out.begin() + off + 32 + len);
    }
    if (target.empty() && owner != std::string(40, '0') && expires > 0) {
        // Ran out, but still in the grace period: only a renewal works (the owner keeps it until then).
        uint64_t grace = 0;
        {
            LOCK(cs_main);
            TemporaryState ts(globalState);
            std::vector<ResultExecute> res = CallContract(dev::Address(reg), ParseHex("137d29d9"), chainman.ActiveChainstate(), chainman.ActiveChain().Height(), dev::Address(), 0, 0);
            if (!res.empty() && res[0].execRes.excepted == dev::eth::TransactionException::None && res[0].execRes.output.size() >= 32)
                grace = AbiWord64(res[0].execRes.output, 0);
        }
        if (tipTime < (int64_t)(expires + grace)) {
            r.pushKV("status", "expired");
            r.pushKV("owner", owner);
            r.pushKV("expires", (int64_t)expires);
            r.pushKV("grace_until", (int64_t)(expires + grace));
            r.pushKV("registered", (int64_t)registered);
            return r;
        }
    }
    if (target.empty()) {
        // A free name can still be reserved (held for the registry's creator, who pays the normal price).
        std::string reservedBy;
        {
            std::vector<unsigned char> q = ParseHex("972940f8");
            q.insert(q.end(), data.begin() + 4, data.end());
            LOCK(cs_main);
            TemporaryState ts(globalState);
            std::vector<ResultExecute> res = CallContract(dev::Address(reg), q, chainman.ActiveChainstate(), chainman.ActiveChain().Height(), dev::Address(), 0, 0);
            if (!res.empty() && res[0].execRes.excepted == dev::eth::TransactionException::None && res[0].execRes.output.size() >= 32) {
                const std::vector<unsigned char>& o = res[0].execRes.output;
                if (std::any_of(o.begin() + 12, o.begin() + 32, [](unsigned char c) { return c != 0; }))
                    reservedBy = HexStr(std::span<const unsigned char>(o.data() + 12, 20));
            }
        }
        r.pushKV("status", reservedBy.empty() ? "free" : "reserved");
        if (!reservedBy.empty()) r.pushKV("reserved_for", reservedBy);
        return r;
    }
    const CScript script(target.begin(), target.end());
    CTxDestination dest;
    r.pushKV("status", "registered");
    r.pushKV("address", ExtractDestination(script, dest) ? EncodeDestination(dest) : "");
    r.pushKV("scriptPubKey", HexStr(target));
    r.pushKV("owner", owner);
    r.pushKV("expires", (int64_t)expires);
    r.pushKV("registered", (int64_t)registered);
    r.pushKV("age_days", tipTime > (int64_t)registered ? (tipTime - (int64_t)registered) / 86400 : 0);
    return r;
}

UniValue CallToContract(const UniValue& params, ChainstateManager &chainman)
{
    LOCK(cs_main);

    CChain& active_chain = chainman.ActiveChain();
    std::string strAddr = params[0].get_str();
    std::string data = params[1].get_str();

    if(data.size() % 2 != 0 || !CheckHex(data))
        throw JSONRPCError(RPC_TYPE_ERROR, "Invalid data (data not hex)");

    dev::Address senderAddress;
    if(!params[2].isNull()){
        CTxDestination qtumSenderAddress = DecodeDestination(params[2].get_str());
        if (IsVaultContractSender(qtumSenderAddress)) {
            // THC: a thc1z vault calls as the first 20 bytes of its program (same as the vault sender rule on chain).
            const auto& prog = std::get<WitnessUnknown>(qtumSenderAddress).GetWitnessProgram();
            senderAddress = dev::Address(HexStr(valtype(prog.begin(), prog.begin() + 20)));
        } else if (const auto* keyid = std::get_if<PKHash>(&qtumSenderAddress)) {
            senderAddress = dev::Address(HexStr(valtype(keyid->begin(), keyid->end())));
        } else if (IsValidDestination(qtumSenderAddress)) {
            throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Sender must be a P2PKH address, a thc1z vault or a 20 byte hex address");
        }else{
            senderAddress = dev::Address(params[2].get_str());
        }

    }
    uint64_t gasLimit=0;
    if(!params[3].isNull()){
        gasLimit = params[3].getInt<int64_t>();
    }

    CAmount nAmount = 0;
    if (!params[4].isNull()){
        nAmount = AmountFromValue(params[4]);
        if (nAmount < 0)
            throw JSONRPCError(RPC_TYPE_ERROR, "Invalid amount for send");
    }

    TemporaryState ts(globalState);
    int blockNum;
    if (params.size() >= 6) {
        if (params[5].isNum()) {
            blockNum = params[5].getInt<int>();
            if ((blockNum < 0 && blockNum != -1) || blockNum > active_chain.Height())
                throw JSONRPCError(RPC_INVALID_PARAMS, "Incorrect block number");
            if (blockNum != -1) {
                ts.SetRoot(uintToh256(active_chain[blockNum]->hashStateRoot), uintToh256(active_chain[blockNum]->hashUTXORoot));
            }
        } else {
            throw JSONRPCError(RPC_INVALID_PARAMS, "Incorrect block number");
        }
    } else {
        blockNum = active_chain.Height();
    }

    dev::Address addrAccount;
    if (strAddr.size() > 0) {
        if (strAddr.size() != 40 || !CheckHex(strAddr))
            throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Incorrect address");
        addrAccount = dev::Address(strAddr);
        if (!globalState->addressInUse(addrAccount))
            throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Address does not exist");
    }

    std::vector<ResultExecute> execResults = CallContract(addrAccount, ParseHex(data), chainman.ActiveChainstate(), blockNum, senderAddress, gasLimit, nAmount);

    if(fRecordLogOpcodes){
        writeVMlog(execResults, chainman.ActiveChain());
    }

    UniValue result(UniValue::VOBJ);
    result.pushKV("address", strAddr);
    result.pushKV("executionResult", executionResultToJSON(execResults[0].execRes));
    result.pushKV("transactionReceipt", transactionReceiptToJSON(execResults[0].txRec));

    return result;
}

void assignJSON(UniValue& entry, const TransactionReceiptInfo& resExec) {
    entry.pushKV("blockHash", resExec.blockHash.GetHex());
    entry.pushKV("blockNumber", uint64_t(resExec.blockNumber));
    entry.pushKV("transactionHash", resExec.transactionHash.GetHex());
    entry.pushKV("transactionIndex", uint64_t(resExec.transactionIndex));
    entry.pushKV("outputIndex", uint64_t(resExec.outputIndex));
    entry.pushKV("from", resExec.from.hex());
    entry.pushKV("to", resExec.to.hex());
    entry.pushKV("cumulativeGasUsed", CAmount(resExec.cumulativeGasUsed));
    entry.pushKV("gasUsed", CAmount(resExec.gasUsed));
    entry.pushKV("contractAddress", resExec.contractAddress.hex());
    std::stringstream ss;
    ss << resExec.excepted;
    entry.pushKV("excepted",ss.str());
    entry.pushKV("exceptedMessage", resExec.exceptedMessage);
    entry.pushKV("bloom", resExec.bloom.hex());
    entry.pushKV("stateRoot", resExec.stateRoot.hex());
    entry.pushKV("utxoRoot", resExec.utxoRoot.hex());
    UniValue createdContracts(UniValue::VARR);
    for (const auto& item : resExec.createdContracts) {
        UniValue contractItem(UniValue::VOBJ);
        contractItem.pushKV("address", item.first.hex());
        contractItem.pushKV("code", HexStr(item.second));
        createdContracts.push_back(contractItem);
    }
    entry.pushKV("createdContracts", createdContracts);
    UniValue destructedContracts(UniValue::VARR);
    for (const dev::Address& contract : resExec.destructedContracts) {
        destructedContracts.push_back(contract.hex());
    }
    entry.pushKV("destructedContracts", destructedContracts);
}

void assignJSON(UniValue& logEntry, const dev::eth::LogEntry& log,
        bool includeAddress) {
    if (includeAddress) {
        logEntry.pushKV("address", log.address.hex());
    }

    UniValue topics(UniValue::VARR);
    for (dev::h256 hash : log.topics) {
        topics.push_back(hash.hex());
    }
    logEntry.pushKV("topics", topics);
    logEntry.pushKV("data", HexStr(log.data));
}

void transactionReceiptInfoToJSON(const TransactionReceiptInfo& resExec, UniValue& entry) {
    assignJSON(entry, resExec);

    const auto& logs = resExec.logs;
    UniValue logEntries(UniValue::VARR);
    for(const auto&log : logs){
        UniValue logEntry(UniValue::VOBJ);
        assignJSON(logEntry, log, true);
        logEntries.push_back(logEntry);
    }
    entry.pushKV("log", logEntries);
}

size_t parseUInt(const UniValue& val, size_t defaultVal) {
    if (val.isNull()) {
        return defaultVal;
    } else {
        int n = val.getInt<int>();
        if (n < 0) {
            throw JSONRPCError(RPC_INVALID_PARAMS, "Expects unsigned integer");
        }

        return n;
    }
}

int parseBlockHeight(const UniValue& val, int numBlocks) {
    if (val.isStr()) {
        auto blockKey = val.get_str();

        if (blockKey == "latest") {
            return numBlocks;
        } else {
            throw JSONRPCError(RPC_INVALID_PARAMS, "invalid block number");
        }
    }

    if (val.isNum()) {
        int blockHeight = val.getInt<int>();

        if (blockHeight < 0) {
            return numBlocks;
        }

        return blockHeight;
    }

    throw JSONRPCError(RPC_INVALID_PARAMS, "invalid block number");
}

int parseBlockHeight(const UniValue& val, int defaultVal, int numBlocks) {
    if (val.isNull()) {
        return defaultVal;
    } else {
        return parseBlockHeight(val, numBlocks);
    }
}

dev::h160 parseParamH160(const UniValue& val) {
    if (!val.isStr()) {
        throw JSONRPCError(RPC_INVALID_PARAMS, "Invalid hex 160");
    }

    auto addrStr = val.get_str();

    if (addrStr.length() != 40 || !CheckHex(addrStr)) {
        throw JSONRPCError(RPC_INVALID_PARAMS, "Invalid hex 160 string");
    }
    return dev::h160(addrStr);
}

void parseParam(const UniValue& val, std::vector<dev::h160> &h160s) {
    if (val.isNull()) {
        return;
    }

    // Treat a string as an array of length 1
    if (val.isStr()) {
        h160s.push_back(parseParamH160(val.get_str()));
        return;
    }

    if (!val.isArray()) {
        throw JSONRPCError(RPC_INVALID_PARAMS, "Expect an array of hex 160 strings");
    }

    auto vals = val.getValues();
    h160s.resize(vals.size());

    std::transform(vals.begin(), vals.end(), h160s.begin(), [](UniValue val) -> dev::h160 {
        return parseParamH160(val);
    });
}

void parseParam(const UniValue& val, std::set<dev::h160> &h160s) {
    std::vector<dev::h160> v;
    parseParam(val, v);
    h160s.insert(v.begin(), v.end());
}

void parseParam(const UniValue& val, std::vector<boost::optional<dev::h256>> &h256s) {
    if (val.isNull()) {
        return;
    }

    if (!val.isArray()) {
        throw JSONRPCError(RPC_INVALID_PARAMS, "Expect an array of hex 256 strings");
    }

    auto vals = val.getValues();
    h256s.resize(vals.size());

    std::transform(vals.begin(), vals.end(), h256s.begin(), [](UniValue val) -> boost::optional<dev::h256> {
        if (val.isNull()) {
            return boost::optional<dev::h256>();
        }

        if (!val.isStr()) {
            throw JSONRPCError(RPC_INVALID_PARAMS, "Invalid hex 256 string");
        }

        auto addrStr = val.get_str();

        if (addrStr.length() != 64 || !CheckHex(addrStr)) {
            throw JSONRPCError(RPC_INVALID_PARAMS, "Invalid hex 256 string");
        }

        return boost::optional<dev::h256>(dev::h256(addrStr));
    });
}

class SearchLogsParams {
public:
    size_t fromBlock;
    size_t toBlock;
    size_t minconf;
    int numBlocks;

    std::set<dev::h160> addresses;
    std::vector<boost::optional<dev::h256>> topics;

    SearchLogsParams(const UniValue& params, int height) {
        numBlocks = height;

        setFromBlock(params[0]);
        setToBlock(params[1]);

        parseParam(params[2]["addresses"], addresses);
        parseParam(params[3]["topics"], topics);

        minconf = parseUInt(params[4], 0);
    }

private:
    void setFromBlock(const UniValue& val) {
        if (!val.isNull()) {
            fromBlock = parseBlockHeight(val, numBlocks);
        } else {
            fromBlock = numBlocks;
        }
    }

    void setToBlock(const UniValue& val) {
        if (!val.isNull()) {
            toBlock = parseBlockHeight(val, numBlocks);
        } else {
            toBlock = numBlocks;
        }
    }

};

UniValue SearchLogs(const UniValue& _params, ChainstateManager &chainman)
{
    if(!fLogEvents)
        throw JSONRPCError(RPC_INTERNAL_ERROR, "Events indexing disabled");

    int curheight = 0;

    LOCK(cs_main);

    SearchLogsParams params(_params, chainman.ActiveChain().Height());

    std::vector<std::vector<uint256>> hashesToBlock;

    curheight = chainman.m_blockman.m_block_tree_db->ReadHeightIndex(params.fromBlock, params.toBlock, params.minconf, hashesToBlock, params.addresses, chainman);

    if (curheight == -1) {
        throw JSONRPCError(RPC_INVALID_PARAMETER, "Incorrect params");
    }

    UniValue result(UniValue::VARR);

    auto topics = params.topics;

    std::set<uint256> dupes;

    for(const auto& hashesTx : hashesToBlock)
    {
        for(const auto& e : hashesTx)
        {

            if(dupes.find(e) != dupes.end()) {
                continue;
            }
            dupes.insert(e);

            std::vector<TransactionReceiptInfo> receipts = pstorageresult->getResult(uintToh256(e));

            for(const auto& receipt : receipts) {
                if(receipt.logs.empty()) {
                    continue;
                }

                if (!topics.empty()) {
                    for (size_t i = 0; i < topics.size(); i++) {
                        const auto& tc = topics[i];

                        if (!tc) {
                            continue;
                        }

                        for (const auto& log: receipt.logs) {
                            auto filterTopicContent = tc.get();

                            if (i >= log.topics.size()) {
                                continue;
                            }

                            if (filterTopicContent == log.topics[i]) {
                                goto push;
                            }
                        }
                    }

                    // Skip the log if none of the topics are matched
                    continue;
                }

            push:

                UniValue tri(UniValue::VOBJ);
                transactionReceiptInfoToJSON(receipt, tri);
                result.push_back(tri);
            }
        }
    }

    return result;
}

CallToken::CallToken(ChainstateManager &_chainman):
    chainman(_chainman)
{
    setQtumTokenExec(this);
}

bool CallToken::execValid(const int &func, const bool &sendTo)
{
    if(func == -1 || sendTo)
        return false;
    return true;
}

bool CallToken::execEventsValid(const int &func, const int64_t &fromBlock)
{
    if(func == -1 || fromBlock < 0)
        return false;
    return true;
}

bool CallToken::exec(const bool &sendTo, const std::map<std::string, std::string> &lstParams, std::string &result, std::string &)
{
    if(sendTo)
        return false;

    UniValue params(UniValue::VARR);

    // Set address
    auto it = lstParams.find(paramAddress());
    if(it != lstParams.end())
        params.push_back(it->second);
    else
        return false;

    // Set data
    it = lstParams.find(paramDatahex());
    if(it != lstParams.end())
        params.push_back(it->second);
    else
        return false;

    // Set sender
    it = lstParams.find(paramSender());
    if(it != lstParams.end())
    {
        if(params.size() == 2)
            params.push_back(it->second);
        else
            return false;
    }

    // Set gas limit
    if(checkGasForCall)
    {
        it = lstParams.find(paramGasLimit());
        if(it != lstParams.end())
        {
            if(params.size() == 3)
            {
                UniValue param(UniValue::VNUM);
                param.setInt(atoi64(it->second));
                params.push_back(param);
            }
            else
                return false;
        }
    }

    // Get execution result
    UniValue response = CallToContract(params, chainman);
    if(!response.isObject() || !response.exists("executionResult"))
        return false;
    UniValue executionResult = response["executionResult"];

    // Get output
    if(!executionResult.isObject() || !executionResult.exists("output"))
        return false;
    UniValue output = executionResult["output"];
    result = output.get_str();

    return true;
}

bool CallToken::execEvents(const int64_t &fromBlock, const int64_t &toBlock, const int64_t& minconf, const std::string &eventName, const std::string &contractAddress, const std::string &senderAddress, const int &numTopics, std::vector<TokenEvent> &result)
{
    UniValue resultVar;
    if(!searchTokenTx(fromBlock, toBlock, minconf, eventName, contractAddress, senderAddress, numTopics, resultVar))
        return false;

    const UniValue& list = resultVar.get_array();
    for(size_t i = 0; i < list.size(); i++)
    {
        // Search the log for events
        const UniValue& eventMap = list[i].get_obj();
        const UniValue& listLog = eventMap["log"].get_array();
        for(size_t i = 0; i < listLog.size(); i++)
        {
            // Skip the not needed events
            const UniValue& eventLog = listLog[i].get_obj();
            const UniValue& topicsList = eventLog["topics"].get_array();
            if(topicsList.size() < (size_t)numTopics) continue;
            if(topicsList[0].get_str() != eventName) continue;

            // Create new event
            TokenEvent tokenEvent;
            tokenEvent.address = eventMap["contractAddress"].get_str();
            if(numTopics > 1)
            {
                tokenEvent.sender = topicsList[1].get_str().substr(24);
                ToQtumAddress(tokenEvent.sender, tokenEvent.sender);
            }
            if(numTopics > 2)
            {
                tokenEvent.receiver = topicsList[2].get_str().substr(24);
                ToQtumAddress(tokenEvent.receiver, tokenEvent.receiver);
            }
            tokenEvent.blockHash = uint256::FromHex(eventMap["blockHash"].get_str()).value_or(uint256::ZERO);
            tokenEvent.blockNumber = eventMap["blockNumber"].getInt<int64_t>();
            tokenEvent.transactionHash = uint256::FromHex(eventMap["transactionHash"].get_str()).value_or(uint256::ZERO);

            // Parse data
            std::string data = eventLog["data"].get_str();
            tokenEvent.value = ToUint256(data);

            result.push_back(tokenEvent);
        }
    }

    return true;
}

bool CallToken::searchTokenTx(const int64_t &fromBlock, const int64_t &toBlock, const int64_t &minconf, const std::string &eventName, const std::string &contractAddress, const std::string &senderAddress, const int &numTopics, UniValue &resultVar)
{
    UniValue params(UniValue::VARR);
    params.push_back(fromBlock);
    params.push_back(toBlock);

    UniValue addresses(UniValue::VARR);
    addresses.push_back(contractAddress);
    UniValue addressesObj(UniValue::VOBJ);
    addressesObj.pushKV("addresses", addresses);
    params.push_back(addressesObj);

    UniValue topics(UniValue::VARR);
    // Skip the event type check
    static std::string nullRecord = uint256().ToString();
    topics.push_back(nullRecord);
    if(numTopics > 1)
    {
        // Match the log with sender address
        topics.push_back(senderAddress);
    }
    if(numTopics > 2)
    {
        // Match the log with receiver address
        topics.push_back(senderAddress);
    }
    UniValue topicsObj(UniValue::VOBJ);
    topicsObj.pushKV("topics", topics);
    params.push_back(topicsObj);

    params.push_back(minconf);

    resultVar = SearchLogs(params, chainman);

    return true;
}

void CallToken::setCheckGasForCall(bool value)
{
    checkGasForCall = value;
}
