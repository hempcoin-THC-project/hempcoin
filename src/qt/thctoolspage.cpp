// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#include <qt/thctoolspage.h>
#include <qt/thcnames_create.h>
#include <qt/thc_templates.h>
#include <arith_uint256.h>
#include <interfaces/wallet.h>
#include <functional>
#include <map>
#include <algorithm>
#include <tinyformat.h>

#include <chainparams.h>
#include <script/script.h>
#include <addresstype.h>
#include <core_io.h>
#include <primitives/transaction.h>
#include <rpc/util.h>
#include <util/strencodings.h>
#include <key_io.h>
#include <clientversion.h>
#include <interfaces/node.h>
#include <util/chaintype.h>
#include <qt/clientmodel.h>
#include <qt/guiutil.h>
#include <util/fs.h>
#include <util/fs_helpers.h>
#include <qt/bitcoinunits.h>
#include <qt/platformstyle.h>
#include <qt/qrimagewidget.h>
#include <qt/sendcoinsrecipient.h>
#include <qt/walletmodel.h>
#include <qt/optionsmodel.h>
#include <memory>
#include <qt/transactionrecord.h>
#include <qt/transactiontablemodel.h>
#include <univalue.h>

#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QSpinBox>
#include <QCryptographicHash>
#include <QDateTime>
#include <QTimeZone>
#include <set>
#include <QFile>
#include <QFileDialog>
#include <QPointer>
#include <QTextStream>
#include <QClipboard>
#include <QDesktopServices>
#include <QDialog>
#include <QDialogButtonBox>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QMessageBox>
#include <qt/askpassphrasedialog.h>
#include <QDir>
#include <QRandomGenerator>
#include <QInputDialog>
#include <QProgressDialog>
#include <QCoreApplication>
#include <QSettings>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QRegularExpression>
#include <QScrollArea>
#include <QTabWidget>
#include <QTableWidget>
#include <QTimer>
#include <QUrl>
#include <QUrlQuery>
#include <QStyle>
#include <qt/tokenitemmodel.h>
#include <QVBoxLayout>

#include <cmath>
#include <memory>
#include <thread>

namespace {
const QString EXPLORER = QStringLiteral("https://explorer.hempcoin.org");
const QString WEBSITE = QStringLiteral("https://hempcoin.org");
constexpr int REWARD_START_MAIN = 730;
constexpr int REWARD_START_TEST = 503;

bool IsTestnet() { return Params().GetChainType() == ChainType::TESTNET; }
int RewardStart() { return IsTestnet() ? REWARD_START_TEST : REWARD_START_MAIN; }
//! Vault addresses: thc1z (FIPS 204), thc1r (hash vault), thc1y (script vault), thc19 (cold staking); tthc1... on the testnet.
bool IsVaultAddress(const std::string& a)
{
    const std::string hrp = Params().Bech32HRP() + "1";
    return a.size() > hrp.size() && a.compare(0, hrp.size(), hrp) == 0 && std::string("zry9").find(a[hrp.size()]) != std::string::npos;
}
constexpr int HALVING = 7884000;

// Brand palette, matching hempcoin.org
const QString C_BG = "#060e07", C_CARD = "#0c1e0e", C_BORDER = "#1f4a26", C_G300 = "#6cc478", C_G500 = "#2d8a3a",
              C_GOLD = "#c9a84c", C_GOLD2 = "#f0d080", C_TXT = "#e2f0e4", C_MUTED = "#7aaa82";

QString pageStyle()
{
    return QString(R"(
#thcTools { background: %1; }
#thcTools QLabel { color: %7; font-family: "DM Sans"; }
#thcTools QLabel#thcHeader { font-family: "Syne"; font-weight: 800; font-size: 36px; color: white; }
#thcTools QLabel#thcHeader2 { font-family: "Syne"; font-weight: 800; font-size: 36px; color: %4; }
#thcTools QLabel#thcTagline { color: %8; font-size: 14px; }
#thcTools QFrame#thcCard { background: %2; border: 1px solid %3; border-radius: 16px; }
#thcTools QFrame#thcCardGold { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1d2a10, stop:1 %2); border: 1px solid %9; border-radius: 16px; }
#thcTools QLabel#thcCardTitle { color: %8; font-size: 12px; font-weight: 600; letter-spacing: 2px; }
#thcTools QLabel#thcCardValue { font-family: "DM Sans"; font-weight: 600; font-size: 32px; color: white; }
#thcTools QLabel#thcCardValueGold { font-family: "DM Sans"; font-weight: 600; font-size: 32px; color: %6; }
#thcTools QLabel#thcCardSub { color: %8; font-size: 13px; }
#thcTools QPushButton#thcAction { background: %4; color: white; border: 0; border-radius: 8px; padding: 9px 16px; font-weight: 600; font-size: 14px; }
#thcTools QPushButton#thcAction:hover { background: #3daa4a; }
#thcTools QPushButton#thcAction:disabled { background: #1a3520; color: #6f8a73; }
#thcTools QPushButton#thcLink { background: transparent; color: %8; border: 0; text-decoration: underline; font-size: 13px; padding: 2px; }
#thcTools QLabel#thcStepTitle { color: white; font-size: 17px; font-weight: 700; }
#thcTools QLabel#thcStepText { color: %7; font-size: 13.5px; }
#thcTools QLabel#thcSection { font-family: "Syne"; font-weight: 800; font-size: 13px; color: %4; letter-spacing: 3px; }
#thcTools QPushButton#thcTile { background: %2; border: 1px solid %3; border-radius: 14px; padding: 18px; text-align: left; color: %7; }
#thcTools QPushButton#thcTile:hover { background: #12301a; border: 1px solid %4; }
#thcTools QPushButton#thcTile:pressed { background: %5; }
#thcTools QCheckBox { spacing: 8px; }
#thcTools QCheckBox::indicator { width: 16px; height: 16px; border: 2px solid #3daa4a; border-radius: 4px; background: %2; }
#thcTools QCheckBox::indicator:checked { background: %5; image: url(:/styles/theme1/app-icons/checkbox_checked); }
)").arg(C_BG, C_CARD, C_BORDER, C_G300, C_G500, C_GOLD2, C_TXT, C_MUTED, C_GOLD);
}

QString dialogStyle()
{
    return QString(R"(
QDialog { background: %1; }
QLabel { color: %6; font-family: "DM Sans"; font-size: 14px; }
QLabel#dlgTitle { font-family: "Syne"; font-weight: 800; font-size: 24px; color: white; }
QLabel#dlgBig { font-family: "DM Sans"; font-weight: 600; font-size: 28px; color: %5; }
QLabel#dlgMono { font-family: monospace; font-size: 14px; color: white; background: %2; border: 1px solid %3; border-radius: 8px; padding: 10px; }
QLabel#dlgWarn { color: #ffe6a8; background: #2a2410; border: 1px solid %7; border-radius: 8px; padding: 10px; }
QLineEdit, QPlainTextEdit { background: %2; color: white; border: 1px solid %3; border-radius: 8px; padding: 8px; font-size: 14px; }
QPushButton { background: %4; color: white; border: 0; border-radius: 8px; padding: 10px 18px; font-weight: 600; font-size: 14px; }
QPushButton:hover { background: #3daa4a; }
QPushButton:disabled { background: #23402a; color: #6f8a73; }
QPushButton#ghost { background: transparent; border: 1px solid %3; }
QTabWidget::pane { border: 1px solid %3; border-radius: 8px; }
QTabBar::tab { background: %2; color: %8; padding: 10px 18px; border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:selected { background: %4; color: white; }
QTableWidget { background: %2; color: white; gridline-color: %3; border: 1px solid %3; }
QHeaderView::section { background: %1; color: %8; border: 0; padding: 6px; }
QCheckBox { color: %6; spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 2px solid #3daa4a; border-radius: 4px; background: %2; }
QCheckBox::indicator:checked { background: %4; image: url(:/styles/theme1/app-icons/checkbox_checked); }
)").arg(C_BG, C_CARD, C_BORDER, C_G500, C_GOLD2, C_TXT, C_GOLD, C_MUTED);
}

QString fmtThc(double v, int decimals = 2)
{
    return QLocale(QLocale::English).toString(v, 'f', decimals);
}

double sumNumbers(const UniValue& obj)
{
    double t = 0;
    if (!obj.isObject()) return 0;
    for (const std::string& k : obj.getKeys()) {
        const UniValue& v = obj[k];
        if (v.isNum()) t += v.get_real();
    }
    return t;
}

QDialog* makeDialog(QWidget* parent, const QString& title, QVBoxLayout** body)
{
    auto* d = new QDialog(parent);
    d->setAttribute(Qt::WA_DeleteOnClose);
    d->setWindowTitle(title);
    d->setStyleSheet(dialogStyle());
    d->setMinimumWidth(620);
    auto* v = new QVBoxLayout(d);
    v->setContentsMargins(26, 22, 26, 22);
    v->setSpacing(12);
    auto* t = new QLabel(title);
    t->setObjectName("dlgTitle");
    v->addWidget(t);
    *body = v;
    return d;
}

QLabel* wrapLabel(const QString& text, const QString& name = QString())
{
    auto* l = new QLabel(text);
    l->setWordWrap(true);
    l->setTextInteractionFlags(Qt::TextSelectableByMouse);
    if (!name.isEmpty()) l->setObjectName(name);
    return l;
}

// THC build 19: claims pay each old address into its own vault address as staking pieces of about 10,000 THC
// (at most 100), all to that same address. A big coin that wins rests 500 blocks; in pieces, only the winning
// piece rests, so a large balance never goes fully idle, and cold vaults (which the staker never splits) are
// covered too. Same rule as the staker's own split (-stakesplittarget 10000, -stakesplitmax 100).
constexpr CAmount CLAIM_PIECE_TARGET{10000 * COIN};
constexpr int CLAIM_PIECE_MAX{100};
constexpr int64_t CLAIM_TX_VBYTES{90000}; // stay under the 100,000 vbyte standard transaction limit

int ClaimPieces(CAmount amount)
{
    if (amount < 2 * CLAIM_PIECE_TARGET) return 1;
    return (int)std::min<CAmount>(amount / CLAIM_PIECE_TARGET, CLAIM_PIECE_MAX);
}

// Fee share one old address pays: 450 sat per vbyte, 180 bytes per old coin, 50 per vault output (piece).
CAmount ClaimFee(size_t coins, int pieces, bool first_in_tx)
{
    return 450 * (180 * (CAmount)coins + 50 * (CAmount)pieces) + (first_in_tx ? 450 * 12 : 0);
}

// One claim slice: coins of one old address that go into one transaction.
// THC: label for a claimed vault, naming the old address it came from, so owners can see the one to one mapping.
// The claim key is the old address (Protect your coins) or its script in hex (Open My Old Wallet).
static std::string ClaimLabel(const std::string& key)
{
    std::string addr = key;
    if (IsHex(key)) {
        const std::vector<unsigned char> raw = ParseHex(key);
        CTxDestination dest;
        if (ExtractDestination(CScript(raw.begin(), raw.end()), dest)) addr = EncodeDestination(dest);
    }
    return "from " + addr;
}

struct ClaimSlice {
    std::string key;
    std::vector<size_t> idx;
    CAmount sum{0};
};

// Groups coins into transactions under the size limit. Each group keeps its order; a big group is cut into slices
// that all pay the same vault address. Two groups never share an output.
std::vector<std::vector<ClaimSlice>> PlanClaimParts(const std::vector<std::pair<std::string, std::vector<size_t>>>& groups,
                                                    const std::vector<CAmount>& amount)
{
    std::vector<std::vector<ClaimSlice>> parts(1);
    int64_t used = 12;
    for (const auto& [key, idx] : groups) {
        ClaimSlice cur{key, {}, 0};
        for (size_t i : idx) {
            const CAmount ns = cur.sum + amount[i];
            int64_t extra = 180 + 50 * (int64_t)(ClaimPieces(ns) - (cur.idx.empty() ? 0 : ClaimPieces(cur.sum)));
            if (used + extra > CLAIM_TX_VBYTES) {
                if (!cur.idx.empty()) parts.back().push_back(cur);
                parts.emplace_back();
                used = 12;
                cur = ClaimSlice{key, {}, 0};
                extra = 180 + 50 * (int64_t)ClaimPieces(amount[i]);
            }
            cur.idx.push_back(i);
            cur.sum += amount[i];
            used += extra;
        }
        if (!cur.idx.empty()) parts.back().push_back(cur);
    }
    while (!parts.empty() && parts.back().empty()) parts.pop_back();
    return parts;
}

// Pays net to addr as ClaimPieces(gross) equal pieces (the first takes the rounding).
void AddPieces(std::vector<std::pair<std::string, CAmount>>& outs, const std::string& addr, CAmount net, CAmount gross)
{
    const int pieces = ClaimPieces(gross);
    const CAmount each = net / pieces;
    outs.emplace_back(addr, net - each * (pieces - 1));
    for (int p = 1; p < pieces; ++p) outs.emplace_back(addr, each);
}

// Unsigned raw transaction. Built here because createrawtransaction refuses the same address twice, and the
// pieces all go to one vault address. Same version, sequence and lock time as createrawtransaction uses.
std::string BuildClaimTx(const std::vector<std::pair<std::string, int>>& ins, const std::vector<std::pair<std::string, CAmount>>& outs)
{
    CMutableTransaction tx;
    for (const auto& [txid, n] : ins) {
        const auto id = Txid::FromHex(txid);
        if (!id) throw std::runtime_error("bad coin id");
        tx.vin.emplace_back(COutPoint(*id, (uint32_t)n));
    }
    for (const auto& [addr, value] : outs) {
        const CTxDestination dest = DecodeDestination(addr);
        if (!IsValidDestination(dest)) throw std::runtime_error("bad vault address");
        tx.vout.emplace_back(value, GetScriptForDestination(dest));
    }
    return EncodeHexTx(CTransaction(tx));
}
} // namespace

ThcToolsPage::ThcToolsPage(const PlatformStyle* platformStyle, QWidget* parent) : QWidget(parent)
{
    setObjectName("thcTools");
    setAttribute(Qt::WA_StyledBackground, true);
    setStyleSheet(pageStyle());

    auto* outer = new QVBoxLayout(this);
    outer->setContentsMargins(0, 0, 0, 0);
    auto* scroll = new QScrollArea;
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setStyleSheet("QScrollArea { background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }");
    outer->addWidget(scroll);

    auto* content = new QWidget;
    content->setObjectName("thcTools");
    content->setAttribute(Qt::WA_StyledBackground, true);
    scroll->setWidget(content);
    auto* v = new QVBoxLayout(content);
    v->setContentsMargins(32, 26, 32, 32);
    v->setSpacing(18);

    // Header
    auto* head = new QHBoxLayout;
    auto* h1 = new QLabel("THC ");
    h1->setObjectName("thcHeader");
    auto* h2 = new QLabel("Tools");
    h2->setObjectName("thcHeader2");
    head->addWidget(h1);
    head->addWidget(h2);
    head->addStretch();
    // HempCoin build number (seedling-build-N on GitHub), so anyone can see at a glance which wallet they run.
#ifdef HEMPCOIN_BUILD
    const QString build_text = tr("Build %1").arg(HEMPCOIN_BUILD);
#else
    const QString build_text = tr("Local build");
#endif
    auto* tag = new QLabel(QString("Since 2013 · Post quantum vaults · Jackpot staking · ") + build_text);
    tag->setToolTip(tr("HempCoin %1, based on Qtum %2").arg(build_text, QString::fromStdString(FormatFullVersion())));
    tag->setObjectName("thcTagline");
    head->addWidget(tag, 0, Qt::AlignBottom);
    if (IsTestnet()) {
        // Nobody should mistake practice coins for real ones.
        auto* tn = new QLabel(tr("TESTNET · practice coins only"));
        tn->setStyleSheet("QLabel{background:#b8860b;color:#111;font-weight:700;padding:3px 10px;border-radius:6px;}");
        head->addWidget(tn, 0, Qt::AlignBottom);
    }
    v->addLayout(head);

    // Health light: one line that says whether everything is fine, and what to do if not.
    healthBar = new QLabel(tr("Checking your wallet..."));
    healthBar->setObjectName("thcHealth");
    healthBar->setWordWrap(true);
    healthBar->setTextFormat(Qt::RichText);
    healthBar->setStyleSheet("QLabel#thcHealth{background:#0f2414;border:1px solid #23402a;border-radius:10px;padding:9px 14px;color:#d6ecd9;font-size:13px;}");
    healthBar->setTextInteractionFlags(Qt::LinksAccessibleByMouse);
    connect(healthBar, &QLabel::linkActivated, this, [this](const QString& link) {
        if (link == "lock" && walletModel) walletModel->lockNow();
    });
    v->addWidget(healthBar);
    // Update notice: shown only when most of the network runs a newer HempCoin build than this one.
    updateBar = new QFrame;
    updateBar->setStyleSheet("QFrame{background:#2c2a08;border:1px solid #c9a84c;border-radius:10px;} QLabel{border:0;color:#ffe6a8;font-size:13px;}");
    {
        auto* ul = new QHBoxLayout(updateBar);
        ul->setContentsMargins(14, 8, 10, 8);
        updateText = new QLabel;
        updateText->setWordWrap(true);
        auto* get = new QPushButton(tr("Get the New Wallet"));
        get->setObjectName("thcAction");
        get->setCursor(Qt::PointingHandCursor);
        ul->addWidget(updateText, 1);
        ul->addWidget(get);
        connect(get, &QPushButton::clicked, this, [this] { openUrl("https://github.com/hempcoin-THC-project/hempcoin/releases"); });
    }
    updateBar->hide();
    v->addWidget(updateBar);

    // Stat cards
    auto* stats = new QGridLayout;
    stats->setSpacing(14);
    stats->addWidget(statCard("YOUR THC", &balanceValue, &balanceSub, "gold"), 0, 0);
    stats->addWidget(statCard("STAKING", &stakeValue, &stakeSub, ""), 0, 1);
    stats->addWidget(statCard("NETWORK", &heightValue, &heightSub, ""), 0, 2);
    stats->addWidget(statCard("IN YOUR VAULT", &vaultValue, &vaultSub, ""), 0, 3);
    v->addLayout(stats);

    // Start here: the three things every holder should do, in plain words.
    auto* sec0 = new QLabel("START HERE");
    sec0->setObjectName("thcSection");
    v->addWidget(sec0);
    auto* g0 = new QGridLayout;
    g0->setSpacing(14);
    auto step = [&](int col, const QString& title, QLabel** text, QPushButton** btn, const QString& btnText) {
        auto* f = new QFrame;
        f->setObjectName("thcCard");
        auto* l = new QVBoxLayout(f);
        l->setContentsMargins(20, 16, 20, 16);
        l->setSpacing(8);
        auto* t = new QLabel(title);
        t->setObjectName("thcStepTitle");
        l->addWidget(t);
        *text = new QLabel;
        (*text)->setObjectName("thcStepText");
        (*text)->setWordWrap(true);
        (*text)->setMinimumHeight(64);
        l->addWidget(*text, 1);
        *btn = new QPushButton(btnText);
        (*btn)->setObjectName("thcAction");
        (*btn)->setCursor(Qt::PointingHandCursor);
        l->addWidget(*btn, 0, Qt::AlignLeft);
        g0->addWidget(f, 0, col);
        return l;
    };
    QLabel*& backupText = stepBackup;
    QPushButton*& backupBtn = backupNowBtn;
    QVBoxLayout* vaultBox = step(0, tr("1. Protect your coins"), &stepVault, &protectBtn, tr("Move Into My Vault"));
    QVBoxLayout* stakeBox = step(1, tr("2. Stake and earn"), &stepStake, &stakeBtn, tr("Start Staking"));
    step(2, tr("3. Back up once"), &backupText, &backupBtn, tr("Back Up Wallet"));
    backupText->setText(tr("One backup file saves everything: your normal coins and every vault. Keep a copy off this computer, "
                           "and save it again after big changes."));
    auto* help = new QPushButton(tr("What is a vault?"));
    help->setObjectName("thcLink");
    help->setCursor(Qt::PointingHandCursor);
    // The way out of a vault is the normal Send button, so show it where people look for it.
    auto* vaultSend = vaultSendBtn = new QPushButton(tr("Send"));
    vaultSend->setObjectName("thcAction");
    vaultSend->setCursor(Qt::PointingHandCursor);
    vaultSend->setToolTip(tr("Your vault is your balance. Send pays anyone straight from it."));
    {
        auto* row = new QHBoxLayout;
        const int at = vaultBox->indexOf(protectBtn);
        vaultBox->removeWidget(protectBtn);
        row->setSpacing(10);
        row->addWidget(protectBtn);
        row->addWidget(vaultSend);
        row->addStretch();
        vaultBox->insertLayout(at, row);
    }
    connect(vaultSend, &QPushButton::clicked, this, [this] { Q_EMIT gotoSend(); });
    vaultBox->addWidget(help, 0, Qt::AlignLeft);
    // Coin Control lets people pick exactly which coins or addresses pay. It is off by default and hidden in
    // Settings, Options, Wallet, so this link turns it on and opens Send, where the Inputs button picks coins.
    auto* pick = new QPushButton(tr("Choose which coins to send"));
    pick->setObjectName("thcLink");
    pick->setCursor(Qt::PointingHandCursor);
    pick->setToolTip(tr("Turns on Coin Control and opens Send. Click Inputs there to tick the coins or addresses that pay."));
    connect(pick, &QPushButton::clicked, this, [this] {
        if (!walletModel) return;
        OptionsModel* om = walletModel->getOptionsModel();
        const bool was_on = om->getCoinControlFeatures();
        if (!was_on) om->setOption(OptionsModel::CoinControlFeatures, true);
        Q_EMIT gotoSend();
        if (!was_on) {
            QMessageBox::information(this, tr("Choose which coins to send"),
                tr("Coin Control is now on. On the Send screen, click Inputs to tick the coins or addresses that should pay. "
                   "Only the ticked coins are used, including for big payments sent in parts.\n\n"
                   "You can turn it off again in Settings, Options, Wallet."));
        }
    });
    vaultBox->addWidget(pick, 0, Qt::AlignLeft);
    auto* maxsafe = new QPushButton(tr("Maximum safety vault"));
    maxsafe->setObjectName("thcLink");
    maxsafe->setCursor(Qt::PointingHandCursor);
    maxsafe->setToolTip(tr("Hash vault storage from your 24 words: security rests on SHA-256 alone. Does not stake."));
    connect(maxsafe, &QPushButton::clicked, this, &ThcToolsPage::hashVault);
    vaultBox->addWidget(maxsafe, 0, Qt::AlignLeft);
    auto* names = new QPushButton(tr("Get a name like tim.thc"));
    names->setObjectName("thcLink");
    names->setCursor(Qt::PointingHandCursor);
    names->setToolTip(tr("A name people can pay instead of a long address. Anyone can type it in Send."));
    connect(names, &QPushButton::clicked, this, &ThcToolsPage::thcNames);
    vaultBox->addWidget(names, 0, Qt::AlignLeft);
    auto* toks = new QPushButton(tr("Make a token or NFT"));
    toks->setObjectName("thcLink");
    toks->setCursor(Qt::PointingHandCursor);
    toks->setToolTip(tr("Create your own token or NFT collection in a few clicks, mint NFTs, and see what was sent to you."));
    connect(toks, &QPushButton::clicked, this, &ThcToolsPage::tokensHub);
    vaultBox->addWidget(toks, 0, Qt::AlignLeft);
    earnLabel = new QLabel;
    earnLabel->setObjectName("thcStepText");
    earnLabel->setWordWrap(true);
    stakeBox->addWidget(earnLabel);
    autoStakeBox = new QCheckBox(tr("Start staking when I open the wallet"));
    autoStakeBox->setChecked(QSettings().value("thcAutoStake", true).toBool());
    stakeBox->addWidget(autoStakeBox);
    connect(autoStakeBox, &QCheckBox::toggled, this, [](bool on) { QSettings().setValue("thcAutoStake", on); });
    connect(protectBtn, &QPushButton::clicked, this, &ThcToolsPage::protectCoins);
    connect(stakeBtn, &QPushButton::clicked, this, &ThcToolsPage::toggleStaking);
    connect(help, &QPushButton::clicked, this, &ThcToolsPage::vaultHelp);
    connect(backupBtn, &QPushButton::clicked, this, [this] { showBackupPrompt(false); });
    auto* restore = new QPushButton(tr("Restore from 24 words"));
    restore->setObjectName("thcLink");
    restore->setCursor(Qt::PointingHandCursor);
    backupText->parentWidget()->layout()->addWidget(restore);
    connect(restore, &QPushButton::clicked, this, &ThcToolsPage::restoreFromWords);
    v->addLayout(g0);

    auto* sec1 = new QLabel("EVERYDAY");
    sec1->setObjectName("thcSection");
    v->addWidget(sec1);
    auto* g1 = new QGridLayout;
    g1->setSpacing(14);
    addTileSignal(g1, 0, "Send", "Send THC to any HempCoin address.", &ThcToolsPage::gotoSend);
    addTileSignal(g1, 1, "Receive", "Show your address and QR code.", &ThcToolsPage::gotoReceive);
    addTile(g1, 2, "My Staking", "Weight, status and how soon you can expect a reward.", SLOT(myStaking()));
    addTile(g1, 3, "Jackpots", "Lucky, wildcard and mega blocks, and the latest winners.", SLOT(jackpots()));
    v->addLayout(g1);

    auto* sec2 = new QLabel("HEMPCOIN SPECIALS");
    sec2->setObjectName("thcSection");
    v->addWidget(sec2);
    auto* g2 = new QGridLayout;
    g2->setSpacing(14);
    addTile(g2, 0, "Old Wallet", "Open My Old Wallet: bring coins in from a Komodo era wallet.dat or pasted keys, straight into your vault.", SLOT(importOldKeys()));
    addTile(g2, 1, "Quantum Vault", "Claim old coins, create vaults, stake from a vault, check or empty a vault by seed.", SLOT(quantumVault()));
    addTile(g2, 2, "Network Vote", "See open votes on network settings and cast yours.", SLOT(networkVote()));
    addTile(g2, 3, "Explorer", "Blocks, jackpots, wake ups and your address on the web.", nullptr);
    v->addLayout(g2);

    auto* secC = new QLabel("CONNECT");
    secC->setObjectName("thcSection");
    v->addWidget(secC);
    auto* gC = new QGridLayout;
    gC->setSpacing(14);
    addTile(gC, 0, "Messages", "Post quantum encrypted messages between vault addresses. Free, nothing on chain.", SLOT(messages()));
    addTile(gC, 1, "Payment Link", "Make a thc: link and QR code with an amount and a note.", SLOT(paymentLink()));
    addTile(gC, 2, "Sign In With THC", "Log in to a website with your vault key. No password, no coins move.", SLOT(signIn()));
    addTile(gC, 3, "Notarize a File", "Stamp a file's fingerprint on chain as proof it existed. Check any stamp.", SLOT(notarize()));
    v->addLayout(gC);

    auto* secP = new QLabel("PROTECT");
    secP->setObjectName("thcSection");
    v->addWidget(secP);
    auto* gP = new QGridLayout;
    gP->setSpacing(14);
    addTile(gP, 0, "Guarded Vault", "Choose who can recover your coins if you lose access, or pass them on. Big moves need a second approval.", SLOT(guardedVault()));
    addTile(gP, 1, "Approvals", "Requests waiting for you to approve, and your own waiting for others.", SLOT(approvals()));
    addTile(gP, 2, "Scam Shield", "Daily limit and a check for lookalike addresses before you pay.", SLOT(scamShield()));
    addTile(gP, 3, "AI Payments", "Let an AI assistant pay small amounts in THC, inside limits you set.", SLOT(agentPayments()));
    v->addLayout(gP);

    auto* secB = new QLabel("THC ON BASE");
    secB->setObjectName("thcSection");
    v->addWidget(secB);
    auto* gB = new QGridLayout;
    gB->setSpacing(14);
    addTile(gB, 0, "Send to Base", "Move THC to Base so it shows in Coinbase, MetaMask and Phantom. Fully backed, one for one.", SLOT(sendToBase()));
    addTile(gB, 1, "Official THC on Base", "The one real THC contract on Base. Anything else using the THC name is fake.", SLOT(officialBase()));
    addTile(gB, 2, "How to Buy THC", "Step by step for the Coinbase app, Phantom and MetaMask.", SLOT(buyGuide()));
    v->addLayout(gB);

    auto* sec3 = new QLabel("SAFETY");
    sec3->setObjectName("thcSection");
    v->addWidget(sec3);
    auto* g3 = new QGridLayout;
    g3->setSpacing(14);
    addTileSignal(g3, 0, "Backup Wallet", "Save a copy of your wallet file somewhere safe.", &ThcToolsPage::backupWallet);
    addTileSignal(g3, 1, "Encrypt Wallet", "Lock your wallet with a password.", &ThcToolsPage::encryptWallet);
    addTileSignal(g3, 2, "Sign Message", "Prove you own an address.", &ThcToolsPage::signMessage);
    addTileSignal(g3, 3, "Verify Message", "Check someone else's signed message.", &ThcToolsPage::verifyMessage);
    addTile(g3, 4, "Combine Coins", "Join many small vault coins (under 1,000 THC each) into a few, when a payment needs too many.", SLOT(combineVaultCoins()));
    v->addLayout(g3);

    auto* sec4 = new QLabel("COMMUNITY");
    sec4->setObjectName("thcSection");
    v->addWidget(sec4);
    auto* g4 = new QGridLayout;
    g4->setSpacing(14);
    auto addLink = [&](int i, const QString& t, const QString& d, const QString& url) {
        addTile(g4, i, t, d, nullptr);
        auto* b = qobject_cast<QPushButton*>(g4->itemAtPosition(i / 4, i % 4)->widget());
        connect(b, &QPushButton::clicked, this, [this, url] { openUrl(url); });
    };
    addLink(0, "Website", "News, the plan and the free tools.", WEBSITE);
    addLink(1, "Share an Idea", "Tell Tim what THC should do next.", WEBSITE + "/#say");
    addLink(2, "Key Finder", "Pull keys out of an old wallet.dat, offline.", WEBSITE + "/tools.html#keys");
    addLink(3, "Verify Genesis", "Rebuild every launch balance yourself.", WEBSITE + "/tools.html#verify");
    v->addLayout(g4);

    // Explorer tile in section 2 opens the explorer
    if (auto* b = qobject_cast<QPushButton*>(g2->itemAtPosition(0, 3)->widget())) {
        connect(b, &QPushButton::clicked, this, [this] { openUrl(EXPLORER); });
    }

    auto* foot = new QLabel("No vote, key or person can ever raise the 300M cap.");
    foot->setObjectName("thcTagline");
    foot->setAlignment(Qt::AlignCenter);
    v->addSpacing(8);
    v->addWidget(foot);
    v->addStretch();

    timer = new QTimer(this);
    connect(timer, &QTimer::timeout, this, &ThcToolsPage::refresh);
    timer->start(15000);
}

QWidget* ThcToolsPage::statCard(const QString& title, QLabel** value, QLabel** sub, const QString& accent)
{
    auto* f = new QFrame;
    f->setObjectName(accent == "gold" ? "thcCardGold" : "thcCard");
    f->setMinimumHeight(128);
    auto* l = new QVBoxLayout(f);
    l->setContentsMargins(20, 16, 20, 16);
    auto* t = new QLabel(title);
    t->setObjectName("thcCardTitle");
    *value = new QLabel("...");
    (*value)->setObjectName(accent == "gold" ? "thcCardValueGold" : "thcCardValue");
    *sub = new QLabel("");
    (*sub)->setObjectName("thcCardSub");
    (*sub)->setWordWrap(true);
    l->addWidget(t);
    l->addWidget(*value);
    l->addWidget(*sub);
    l->addStretch();
    return f;
}

void ThcToolsPage::addTile(QGridLayout* grid, int index, const QString& title, const QString& text, const char* slot)
{
    auto* b = new QPushButton;
    b->setObjectName("thcTile");
    b->setCursor(Qt::PointingHandCursor);
    b->setMinimumHeight(112);
    b->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    auto* l = new QVBoxLayout(b);
    l->setContentsMargins(18, 14, 18, 14);
    auto* t = new QLabel(title);
    t->setStyleSheet(QString("font-family: 'Syne'; font-weight: 800; font-size: 18px; color: %1; background: transparent;").arg(C_G300));
    t->setAttribute(Qt::WA_TransparentForMouseEvents);
    auto* d = new QLabel(text);
    d->setWordWrap(true);
    d->setStyleSheet(QString("font-size: 13px; color: %1; background: transparent;").arg(C_MUTED));
    d->setAttribute(Qt::WA_TransparentForMouseEvents);
    l->addWidget(t);
    l->addWidget(d);
    l->addStretch();
    grid->addWidget(b, index / 4, index % 4);
    if (slot) connect(b, SIGNAL(clicked()), this, slot);
}

void ThcToolsPage::addTileSignal(QGridLayout* grid, int index, const QString& title, const QString& text, void (ThcToolsPage::*sig)())
{
    addTile(grid, index, title, text, nullptr);
    auto* b = qobject_cast<QPushButton*>(grid->itemAtPosition(index / 4, index % 4)->widget());
    connect(b, &QPushButton::clicked, this, sig);
}

void ThcToolsPage::setWalletModel(WalletModel* model)
{
    walletModel = model;
    if (model) connect(model, &WalletModel::keepUnlockedChanged, this, [this] { refresh(); });
    refresh();
}

void ThcToolsPage::setClientModel(ClientModel* model)
{
    clientModel = model;
    refresh();
}

UniValue ThcToolsPage::rpc(const std::string& method, const UniValue& params, bool wallet)
{
    interfaces::Node* node = walletModel ? &walletModel->node() : clientModel ? &clientModel->node() : nullptr;
    if (!node) throw std::runtime_error("Wallet is still loading");
    if (node->shutdownRequested()) throw std::runtime_error("HempCoin is closing");
    std::string uri;
    if (wallet && walletModel) {
        QByteArray enc = QUrl::toPercentEncoding(walletModel->getWalletName());
        uri = "/wallet/" + std::string(enc.constData(), enc.length());
    }
    return node->executeRpc(method, params, uri);
}

QString ThcToolsPage::rpcError(const std::exception_ptr& e) const
{
    try {
        std::rethrow_exception(e);
    } catch (const UniValue& obj) {
        const UniValue& m = obj.find_value("message");
        return m.isStr() ? QString::fromStdString(m.get_str()) : QString::fromStdString(obj.write());
    } catch (const std::exception& ex) {
        return QString::fromStdString(ex.what());
    } catch (...) {
        return tr("Unknown error");
    }
}

static constexpr int THC_STAKE_MATURITY{500}; // blocks a coin waits before it can stake (and a winning coin before it can be spent)

static int g_thc_spacing{32}; // seconds per block, read from the node

static QString blocksToTime(int blocks, bool clock = false)
{
    const qint64 secs = qint64(std::max(0, blocks)) * g_thc_spacing;
    if (clock) return QDateTime::currentDateTime().addSecs(secs).toString("h:mm ap");
    if (secs < 60) return QObject::tr("under a minute");
    if (secs < 3600) return QObject::tr("about %1 min").arg(secs / 60 + 1);
    return QObject::tr("about %1 h %2 min").arg(secs / 3600).arg((secs % 3600) / 60);
}

void ThcToolsPage::refresh()
{
    if (!isVisible() && walletModel) {
        // Still refresh once so the page is ready, but avoid work while hidden.
    }
    try {
        UniValue b = rpc("getbalances", UniValue(UniValue::VARR));
        double total = sumNumbers(b["mine"]);
        balanceValue->setText(fmtThc(total));
        balanceValue->setToolTip(QLocale(QLocale::English).toString(total, 'f', 8) + " THC");
        double imm = b["mine"]["immature"].isNum() ? b["mine"]["immature"].get_real() : 0;
        balanceSub->setText(imm > 0 ? tr("%1 THC maturing from staking").arg(fmtThc(imm)) : tr("THC in this wallet"));
    } catch (...) {
        balanceValue->setText("--");
        balanceSub->setText(tr("Open or create a wallet"));
    }
    // Coins in vaults and coins not in vaults, from the wallet's own coin list.
    double inVault = 0, notVault = 0;
    bool haveCoins = false;
    std::set<std::string> normalKeys; // coins that can be spent now
    try {
        UniValue lp(UniValue::VARR);
        lp.push_back(0);
        const UniValue u = rpc("listunspent", lp);
        for (size_t i = 0; i < u.size(); ++i) {
            const UniValue& c = u[i];
            if (c["spendable"].isBool() && !c["spendable"].get_bool()) continue;
            const double amt = c["amount"].isNum() ? c["amount"].get_real() : 0;
            const std::string a = c["address"].isStr() ? c["address"].get_str() : std::string();
            (IsVaultAddress(a) ? inVault : notVault) += amt;
            if (c["txid"].isStr() && c["vout"].isNum()) normalKeys.insert(c["txid"].get_str() + ":" + std::to_string(c["vout"].getInt<int>()));
        }
        haveCoins = true;
    } catch (...) {
    }
    // THC: vault coins that just won a block are not in the list above (they are resting and can't be spent yet).
    // Count them, and when each comes back, so the screen always shows the whole vault.
    double restingAmt = 0, youngAmt = 0;
    int restLate = 0, youngLate = 0;
    std::map<int, double> restByLeft; // blocks until back -> THC coming back then
    std::set<std::string> vaultAddrs;
    {
        int MATURITY = THC_STAKE_MATURITY;
        try {
            const UniValue si = rpc("getvaultstakinginfo", UniValue(UniValue::VARR), false);
            if (si["maturity"].isNum()) MATURITY = si["maturity"].getInt<int>();
            if (si["target_spacing"].isNum()) g_thc_spacing = std::max(1, si["target_spacing"].getInt<int>());
        } catch (...) {
        }
        thcMaturity = MATURITY;
        try {
            UniValue lp(UniValue::VARR);
            lp.push_back(0); lp.push_back(9999999); lp.push_back(UniValue(UniValue::VARR)); lp.push_back(true);
            UniValue q(UniValue::VOBJ); q.pushKV("include_immature_coinbase", true);
            lp.push_back(q);
            const UniValue u = rpc("listunspent", lp);
            for (size_t i = 0; i < u.size(); ++i) {
                const UniValue& c = u[i];
                const std::string a = c["address"].isStr() ? c["address"].get_str() : std::string();
                if (!IsVaultAddress(a)) continue;
                vaultAddrs.insert(a);
                const double amt = c["amount"].isNum() ? c["amount"].get_real() : 0;
                const int conf = c["confirmations"].isNum() ? c["confirmations"].getInt<int>() : 0;
                const std::string key = c["txid"].get_str() + ":" + std::to_string(c["vout"].getInt<int>());
                const bool resting = !normalKeys.count(key); // only in the list that includes just won coins
                const int left = std::max(0, MATURITY - conf);
                if (resting) {
                    restingAmt += amt;
                    restByLeft[left] += amt;
                    restLate = std::max(restLate, left);
                } else if (conf < MATURITY) {
                    youngAmt += amt;
                    youngLate = std::max(youngLate, left);
                }
            }
        } catch (...) {
        }
    }
    // Staking: vault coins stake through vault staking, normal coins through regular staking.
    bool regularOn = false;
    double regularWeight = 0, netWeight = 0;
    qint64 et = 0;
    try {
        UniValue s = rpc("getstakinginfo", UniValue(UniValue::VARR));
        regularOn = s["staking"].isBool() && s["staking"].get_bool();
        regularWeight = s["weight"].isNum() ? s["weight"].get_real() / 1e8 : 0;
        netWeight = s["netstakeweight"].isNum() ? s["netstakeweight"].get_real() / 1e8 : 0;
        et = s["expectedtime"].isNum() ? s["expectedtime"].getInt<int64_t>() : 0;
    } catch (...) {
    }
    int vCoins = 0, vMature = 0, vBlocks = 0;
    double vWeight = 0;
    vaultStakingOn = false;
    try {
        UniValue st = rpc("getvaultstakinginfo", UniValue(UniValue::VARR), false);
        vaultStakingOn = st["running"].isBool() && st["running"].get_bool();
        vCoins = st["coins"].isNum() ? st["coins"].getInt<int>() : 0;
        vMature = st["mature_coins"].isNum() ? st["mature_coins"].getInt<int>() : 0;
        vBlocks = st["blocks_staked"].isNum() ? st["blocks_staked"].getInt<int>() : 0;
        vWeight = st["weight"].isNum() ? st["weight"].get_real() : (st["weight"].isStr() ? QString::fromStdString(st["weight"].get_str()).toDouble() : 0);
    } catch (...) {
    }
    // THC: staking follows the coins. If some vault coins sit at addresses the staker doesn't know yet (change, a payment,
    // Move Into My Vault, Combine Coins), add them now when the wallet is open; if it is locked, say so on the health light.
    uncoveredAmt = 0;
    if (vaultStakingOn) {
        try {
            const UniValue st = rpc("getvaultstakinginfo", UniValue(UniValue::VARR), false);
            std::set<std::string> staking;
            if (st["addresses"].isArray()) for (size_t i = 0; i < st["addresses"].size(); ++i) staking.insert(st["addresses"][i].get_str());
            std::set<std::string> missing;
            for (const auto& a : vaultAddrs) if (!staking.count(a)) missing.insert(a);
            if (!missing.empty()) {
                UniValue lp(UniValue::VARR);
                lp.push_back(0); lp.push_back(9999999); lp.push_back(UniValue(UniValue::VARR)); lp.push_back(true);
                UniValue q(UniValue::VOBJ); q.pushKV("include_immature_coinbase", true); lp.push_back(q);
                const UniValue u = rpc("listunspent", lp);
                for (size_t i = 0; i < u.size(); ++i)
                    if (u[i]["address"].isStr() && missing.count(u[i]["address"].get_str())) uncoveredAmt += u[i]["amount"].get_real();
                if (walletModel && walletModel->getEncryptionStatus() != WalletModel::Locked && startVaultStaking().isEmpty()) {
                    uncoveredAmt = 0; // added; the staker picks them up at once
                }
            }
        } catch (...) {
        }
    }
    // Build 19: both tiles say the same thing, by the clock: "31,000 resting until 4:45 pm", or with two or more
    // wins "1,550,000 back at 2:50 pm, all back at 4:45 pm" (first group and last group).
    QString restText;
    if (!restByLeft.empty()) {
        if (restByLeft.size() == 1)
            restText = tr("%1 resting until %2").arg(fmtThc(restingAmt, 0), blocksToTime(restLate, true));
        else
            restText = tr("%1 back at %2, all back at %3").arg(fmtThc(restByLeft.begin()->second, 0), blocksToTime(restByLeft.begin()->first, true), blocksToTime(restLate, true));
    }
    const bool on = vaultStakingOn || (regularOn && regularWeight > 0);
    stakeValue->setText(on ? "ON" : "OFF");
    stakeValue->setStyleSheet(QString("color: %1;").arg(on ? C_G300 : "#e0a050"));
    const double w = vWeight + regularWeight;
    QString when = et <= 0 ? (on ? tr("calculating") : tr("not staking yet")) : et < 3600 ? tr("about %1 min").arg(et / 60 + 1) : et < 172800 ? tr("about %1 hours").arg(et / 3600) : tr("about %1 days").arg(et / 86400);
    const double vaultTotal = inVault + restingAmt;
    if (vaultStakingOn) {
        QString s = tr("Staking %1 of %2 THC").arg(fmtThc(vWeight, 0), fmtThc(vaultTotal, 0));
        if (restingAmt > 0) s += " · " + restText;
        else if (youngAmt > 0) s += tr(" · %1 starts in %2").arg(fmtThc(youngAmt, 0), blocksToTime(youngLate));
        // Build 19: how often this wallet should win, from its staking weight against the whole network's
        // (same estimate as getstakinginfo's expectedtime: block spacing x network weight / our weight).
        if (vWeight > 0 && netWeight > 0) {
            const double secs = g_thc_spacing * netWeight / vWeight;
            const QString every = secs < 3600 ? tr("%1 min").arg(std::max<qint64>(1, qint64(secs / 60 + 0.5)))
                                  : secs < 172800 ? tr("%1 h").arg(QLocale(QLocale::English).toString(secs / 3600, 'f', secs < 36000 ? 1 : 0))
                                  : tr("%1 days").arg(QLocale(QLocale::English).toString(secs / 86400, 'f', 0));
            s += tr(" · about one win every %1").arg(every);
        }
        s += tr(" · %1 blocks won").arg(vBlocks);
        stakeSub->setText(s);
    } else {
        stakeSub->setText(tr("Weight %1 THC · next reward %2").arg(fmtThc(w, 0), when));
    }

    if (vaultSendBtn) vaultSendBtn->setText(tr("Send")); // the theme upper cases buttons when first drawn
    if (haveCoins) {
        vaultValue->setText(fmtThc(inVault + restingAmt));
        vaultSub->setText(notVault > 0.00000001 ? tr("%1 THC not in a vault yet").arg(fmtThc(notVault))
                          : restingAmt > 0 ? tr("All protected · %1 (resting coins can't be sent until then)").arg(restText)
                          : inVault > 0 ? tr("All your THC is protected") : tr("Post quantum protection"));
        if (notVault > 0.00000001) {
            stepVault->setText(tr("<b style='color:%1'>%2 THC is not in a vault.</b> Old style addresses (they start with %3) are not safe "
                                  "from future quantum computers, and their coins freeze one day. One click moves them into your vault.")
                                   .arg(C_GOLD2, fmtThc(notVault), IsTestnet() ? "t" : "T"));
            protectBtn->setEnabled(true);
            protectBtn->setText(tr("Move Into My Vault"));
        } else if (inVault + restingAmt > 0) {
            stepVault->setText(tr("<b style='color:%1'>Done.</b> All %2 THC is in your vault, protected by post quantum keys. "
                                  "Your vault is your balance: use Send to pay anyone, nothing to unlock. New coins sent to your Receive address land in the vault too.").arg(C_G300, fmtThc(inVault + restingAmt)));
            protectBtn->setEnabled(false);
            protectBtn->setText(tr("All Protected"));
        } else {
            stepVault->setText(tr("No coins yet. Receive THC, or bring old coins in with Open My Old Wallet below. "
                                  "Your Receive address is a vault, so new coins are protected right away."));
            protectBtn->setEnabled(false);
            protectBtn->setText(tr("Move Into My Vault"));
        }
    }
    if (vaultStakingOn) {
        QString detail;
        if (restingAmt > 0)
            detail += tr("Coins that won are resting: %1 THC (%2). A winning coin rests %3 blocks before it can stake or be sent again; "
                         "big coins come back in pieces so only one piece rests next time. ").arg(fmtThc(restingAmt, 0), restText).arg(thcMaturity);
        if (youngAmt > 0)
            detail += tr("%1 THC arrived recently and starts staking in %2 (new coins wait %3 blocks first). ").arg(fmtThc(youngAmt, 0), blocksToTime(youngLate)).arg(thcMaturity);
        stepStake->setText(tr("<b style='color:%1'>Staking is ON.</b> Each block you win pays at least 0.9 THC into your vault. %2"
                              "Keep this wallet open and online.").arg(C_G300, detail));
        stakeBtn->setText(tr("Stop Staking"));
        stakeBtn->setEnabled(true);
    } else if (inVault + restingAmt > 0) {
        stepStake->setText(tr("Your vault coins can earn staking rewards: at least 0.9 THC for every block you win, plus jackpot blocks. "
                              "Press Start Staking and keep the wallet open."));
        stakeBtn->setText(tr("Start Staking"));
        stakeBtn->setEnabled(true);
    } else {
        stepStake->setText(tr("Move coins into your vault first (step 1). Then press Start Staking and keep the wallet open."));
        stakeBtn->setText(tr("Start Staking"));
        stakeBtn->setEnabled(false);
    }
    // Staking needs the password once per session when the wallet is locked.
    if (!vaultStakingOn && inVault + restingAmt > 0 && walletModel && walletModel->getEncryptionStatus() == WalletModel::Locked) {
        stepStake->setText(tr("<b style='color:%1'>Your wallet is locked.</b> Press Start Staking and enter your password once per session. "
                              "Your vault coins can then earn at least 0.9 THC for every block you win.").arg(C_GOLD2));
    }
    // Staked blocks are refused by other nodes if this computer's clock runs more than 3 seconds fast.
    try {
        const UniValue ni = rpc("getnetworkinfo", UniValue(UniValue::VARR), false);
        const int64_t off = ni["timeoffset"].isNum() ? ni["timeoffset"].getInt<int64_t>() : 0;
        if (inVault > 0 && (off >= 2 || off <= -2)) {
            stepStake->setText(stepStake->text() + tr("<br><b style='color:%1'>Your clock is about %2 seconds off.</b> Turn on automatic time sync "
                                                      "in your computer's date and time settings, or your staked blocks may be refused.")
                                                       .arg(C_GOLD2).arg(off < 0 ? -off : off));
        }
    } catch (...) {}
    // Backup reminder: after every vault move until a backup or a 24 word check is saved.
    if (stepBackup && backupNowBtn) {
        QSettings st;
        const QString w = walletModel ? walletModel->getWalletName() : QString();
        const qint64 last = st.value("thcLastBackup/" + w, 0).toLongLong();
        const qint64 moved = st.value("thcLastVaultMove/" + w, 0).toLongLong();
        const bool due = inVault > 0 && (last == 0 || moved > last);
        const QString when = last ? QDateTime::fromSecsSinceEpoch(last).toString("MMM d, yyyy") : tr("never");
        if (due) {
            stepBackup->setText(tr("<b style='color:%1'>Back up now.</b> Your vault coins are protected by this wallet's keys. "
                                   "Save a backup file or write down your 24 words. Last backup: %2").arg(C_GOLD2, when));
            backupNowBtn->setText(tr("Back Up Now"));
        } else {
            stepBackup->setText(tr("One backup file or your 24 words save everything: your normal coins and every vault. Keep a copy off "
                                   "this computer. Last backup: %1").arg(when));
            backupNowBtn->setText(tr("Back Up Wallet"));
        }
        st.setValue("thcBackupDue/" + w, due);
    }
    // Start staking by itself once per session, if the holder wants that and the wallet is not locked.
    if (!autoStakeTried && !vaultStakingOn && inVault + restingAmt > 0 && walletModel && autoStakeBox && autoStakeBox->isChecked()) {
        autoStakeTried = true;
        if (walletModel->getEncryptionStatus() != WalletModel::Locked) {
            if (startVaultStaking().isEmpty()) QTimer::singleShot(1500, this, &ThcToolsPage::refresh);
        } else {
            // Locked: ask once, plainly, instead of silently not staking.
            QTimer::singleShot(800, this, [this] {
                if (vaultStakingOn || !walletModel || walletModel->getEncryptionStatus() != WalletModel::Locked) return;
                if (QMessageBox::question(this, tr("Start staking"),
                        tr("Your wallet is locked, so staking hasn't started.\n\nEnter your password once to start staking for this session. "
                           "Staking keeps running after the wallet locks again."),
                        QMessageBox::Yes | QMessageBox::No, QMessageBox::Yes) == QMessageBox::Yes) toggleStaking();
            });
        }
    }
    // THC names: renew names with auto renew on, soon after start and then every 6 hours (staking wallets stay open
    // for months), after staking had its turn.
    if (walletModel && clientModel && QDateTime::currentSecsSinceEpoch() - autoRenewLast > 6 * 3600 &&
        !clientModel->node().isInitialBlockDownload()) {
        autoRenewLast = QDateTime::currentSecsSinceEpoch();
        QTimer::singleShot(20000, this, &ThcToolsPage::autoRenewNames);
    }
    if (walletModel && clientModel && !rescueAsked && !clientModel->node().isInitialBlockDownload()) {
        QTimer::singleShot(25000, this, &ThcToolsPage::checkRescueReady);
    }
    try {
        int h = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>();
        heightValue->setText(QLocale(QLocale::English).toString(h));
        // Reward start, halving interval and supply come from the chain itself, so they always match the real rules.
        int start = RewardStart(), halving = HALVING;
        double supply = -1, maxSupply = 300000000;
        try {
            UniValue bp(UniValue::VARR);
            bp.push_back(h);
            const UniValue bi = rpc("getthcblockinfo", bp, false);
            if (bi["reward_start"].isNum()) start = bi["reward_start"].getInt<int>();
            if (bi["halving_interval"].isNum() && bi["halving_interval"].getInt<int>() > 0) halving = bi["halving_interval"].getInt<int>();
            if (bi["supply"].isNum()) supply = bi["supply"].get_real();
            if (bi["max_supply"].isNum() && bi["max_supply"].get_real() > 0) maxSupply = bi["max_supply"].get_real();
        } catch (...) {
        }
        const QString supplyLine = supply >= 0 ? tr("<br>Supply %1M of %2M max").arg(QLocale(QLocale::English).toString(supply / 1e6, 'f', 1),
                                                                                    QLocale(QLocale::English).toString(maxSupply / 1e6, 'f', 0))
                                               : QString();
        if (h < start) {
            heightSub->setText(tr("Staking rewards start at block %1").arg(start) + supplyLine);
        } else {
            const int left = halving - ((h - start) % halving);
            const QDateTime when = QDateTime::currentDateTime().addSecs(qint64(left) * g_thc_spacing);
            const double years = double(left) * g_thc_spacing / (365.25 * 86400);
            heightSub->setText(tr("Block height · next halving in %1 blocks, about %2 (%3)")
                                   .arg(QLocale(QLocale::English).toString(left),
                                        years >= 1.5 ? tr("%1 years").arg(QLocale(QLocale::English).toString(years, 'f', 1))
                                                     : tr("%1 days").arg(int(years * 365.25 + 0.5)),
                                        QLocale(QLocale::English).toString(when.date(), "MMM yyyy")) + supplyLine);
        }
    } catch (...) {
        heightValue->setText("--");
    }
    refreshEarnings();
    refreshHealth(vaultStakingOn, regularOn, inVault, notVault);
}

void ThcToolsPage::refreshEarnings()
{
    if (!earnLabel || !walletModel || !walletModel->getTransactionTableModel()) return;
    TransactionTableModel* ttm = walletModel->getTransactionTableModel();
    const QDateTime now = QDateTime::currentDateTime();
    const QDateTime dayStart(now.date(), QTime(0, 0));
    const QDateTime weekAgo = now.addDays(-7);
    qint64 today = 0, week = 0, all = 0;
    int wins = 0;
    for (int r = 0; r < ttm->rowCount(QModelIndex()); ++r) {
        const QModelIndex i = ttm->index(r, 0);
        if (i.data(TransactionTableModel::TypeRole).toInt() != TransactionRecord::Generated) continue;
        const qint64 a = i.data(TransactionTableModel::AmountRole).toLongLong();
        if (a <= 0) continue;
        const QDateTime d = i.data(TransactionTableModel::DateRole).toDateTime();
        all += a;
        ++wins;
        if (d >= weekAgo) week += a;
        if (d >= dayStart) today += a;
    }
    if (wins == 0) {
        earnLabel->setText(tr("Earned so far: nothing yet. Your first reward shows here."));
        return;
    }
    auto f = [](qint64 v) { return fmtThc(v / 1e8, 2); };
    earnLabel->setText(tr("<b>Earned</b> today %1 · last 7 days %2 · all time %3 THC (%4 blocks won)")
                           .arg(f(today), f(week), f(all)).arg(wins));
}

void ThcToolsPage::refreshHealth(bool vaultStakingOn, bool regularOn, double inVault, double notVault)
{
    if (!healthBar) return;
    int peers = 0, behind = 0;
    bool ibd = false;
    int64_t offset = 0, tipAge = 0;
    UniValue peerInfo(UniValue::VARR);
    try {
        const UniValue ni = rpc("getnetworkinfo", UniValue(UniValue::VARR), false);
        peers = ni["connections"].isNum() ? ni["connections"].getInt<int>() : 0;
        offset = ni["timeoffset"].isNum() ? ni["timeoffset"].getInt<int64_t>() : 0;
        const UniValue bc = rpc("getblockchaininfo", UniValue(UniValue::VARR), false);
        ibd = bc["initialblockdownload"].isBool() && bc["initialblockdownload"].get_bool();
        behind = std::max(0, bc["headers"].getInt<int>() - bc["blocks"].getInt<int>());
        const int64_t tipTime = bc["time"].isNum() ? bc["time"].getInt<int64_t>() : bc["mediantime"].getInt<int64_t>();
        tipAge = QDateTime::currentSecsSinceEpoch() - tipTime;
        peerInfo = rpc("getpeerinfo", UniValue(UniValue::VARR), false);
    } catch (...) {
        healthBar->setText(tr("Starting up..."));
        return;
    }
    const QString w = walletModel ? walletModel->getWalletName() : QString();
    const bool backupDue = QSettings().value("thcBackupDue/" + w, false).toBool();
    const bool hasCoins = inVault + notVault > 0;
    const bool staking = vaultStakingOn || regularOn;
    const int64_t off = offset < 0 ? -offset : offset;

    QString level = "good", msg;
    bool ui_prelaunch = false;
    auto set = [&](const QString& lv, const QString& m) {
        if (level == "bad" || (level == "warn" && lv != "bad")) return; // keep the most serious problem
        level = lv;
        msg = m;
    };
    // Before the mainnet launch there is no network to join yet: say when it starts instead of "not connected".
    {
        const auto& cp = Params().GetConsensus();
        const int64_t snapshot_time = cp.nThcBootstrapStart - 86400;   // snapshot blocks one day before block 230
        const int64_t now_s = GetTime();
        if (cp.nThcBootstrapStart > 0 && clientModel && clientModel->getNumBlocks() == 0 && now_s < snapshot_time + 6 * 3600) {
            set("good", tr("<b>The HempCoin network starts %1 UTC.</b> Nothing to do until then. Leave the wallet open or start it again then; it connects by itself.")
                          .arg(QDateTime::fromSecsSinceEpoch(snapshot_time, QTimeZone::utc()).toString("dddd MMMM d, yyyy, HH:mm")));
            level = "good";
            ui_prelaunch = true;
        }
    }
    if (peers == 0 && !ui_prelaunch) set("bad", tr("<b>Not connected.</b> Check your internet connection. The wallet keeps trying by itself."));
    if (off >= 3) set("bad", tr("<b>Your clock is %1 seconds off.</b> Turn on \"Set time automatically\" in your computer's date and time settings. "
                                "Staking needs the clock within 3 seconds.").arg(off));
    if (ui_prelaunch) {}
    else if (ibd || behind > 10) set("warn", tr("<b>Catching up</b> with the network: %1 blocks to go. Keep the wallet open.").arg(QLocale(QLocale::English).toString(behind)));
    else if (peers > 0 && tipAge > 2 * 3600) set("warn", tr("<b>No new block for %1 hours.</b> If this lasts, close and reopen the wallet.").arg(tipAge / 3600));
    if (off == 2) set("warn", tr("<b>Your clock is 2 seconds off.</b> Turn on \"Set time automatically\" in your date and time settings before it gets worse."));
    if (backupDue) set("warn", tr("<b>Back up your wallet.</b> Use step 3 below. It takes a minute."));
    if (hasCoins && inVault > 0 && !staking) {
        set("warn", walletModel && walletModel->getEncryptionStatus() == WalletModel::Locked
                        ? tr("<b>Staking is off.</b> Press Start Staking in step 2 and enter your password once.")
                        : tr("<b>Staking is off.</b> Turn it on in step 2 to earn rewards."));
    }
    if (staking && uncoveredAmt > 0)
        set("warn", tr("<b>%1 THC isn't staking yet.</b> It arrived at a new vault address. Press Stop Staking, then Start Staking, to add it.").arg(fmtThc(uncoveredAmt, 0)));
    if (notVault > 0.00000001) set("warn", tr("<b>Some coins are not in your vault yet.</b> Use step 1 to protect them."));

    auto tick = [](bool ok) { return ok ? QString::fromUtf8("\xE2\x9C\x93") : QString("!"); };
    const QString tip = tr("%1 Synced\n%2 Connected (%3 peers)\n%4 Clock on time\n%5 Backed up\n%6 Staking")
                            .arg(tick(!ibd && behind <= 10 && tipAge <= 2 * 3600), tick(peers > 0)).arg(peers)
                            .arg(tick(off < 2), tick(!backupDue), tick(staking || !hasCoins));
    if (level == "good" && !ui_prelaunch) {
        msg = tr("<b>All good.</b> Synced · %1 peers · clock on time%2%3")
                  .arg(peers)
                  .arg(hasCoins ? tr(" · backed up") : QString())
                  .arg(staking ? tr(" · staking") : QString());
    }
    const QString dot = level == "good" ? "#4cc95a" : level == "warn" ? "#f5c542" : "#ff6b5e";
    QString lockLine;
    if (walletModel && walletModel->keepUnlockedActive()) {
        const int mins = std::max(1, (walletModel->keepUnlockedSecondsLeft() + 59) / 60);
        lockLine = tr("<br><span style='color:%1'>&#128275; Unlocked for %2 more min, then it locks by itself.</span> "
                      "<a href='lock' style='color:%1'>Lock now</a>").arg(C_GOLD2).arg(mins);
    }
    healthBar->setText(QString("<span style='color:%1;font-size:16px'>&#9679;</span>&nbsp; %2%3").arg(dot, msg, lockLine));
    healthBar->setToolTip(tip);

    // Update notice. Nodes tell each other their build in the user agent, like /HempCoin:30.3.0(b15)/.
#ifdef HEMPCOIN_BUILD
    static const QRegularExpression re("[(;]\\s*b(\\d+)\\s*[;)]");
    int newer = 0, newest = HEMPCOIN_BUILD;
    for (size_t i = 0; i < peerInfo.size(); ++i) {
        const UniValue& p = peerInfo[i];
        if (!p["subver"].isStr()) continue;
        const auto m = re.match(QString::fromStdString(p["subver"].get_str()));
        if (!m.hasMatch()) continue;
        const int b = m.captured(1).toInt();
        if (b > HEMPCOIN_BUILD) {
            ++newer;
            newest = std::max(newest, b);
        }
    }
    const bool show = newer >= 2 && newer * 2 >= (int)peerInfo.size();
    if (show) updateText->setText(tr("<b>A newer wallet is out (Build %1).</b> Most of the network already runs it. You have Build %2. "
                                     "Install the new one to keep staking and stay in sync.").arg(newest).arg(HEMPCOIN_BUILD));
    updateBar->setVisible(show);
#endif
}

QString ThcToolsPage::startVaultStaking()
{
    try {
        UniValue sp(UniValue::VARR);
        sp.push_back(true); // also the next receive and change addresses, so new coins stake without a restart
        UniValue seeds = rpc("getvaultstakingseeds", sp);
        if (seeds.empty()) return tr("No coins in this wallet's vaults yet.");
        UniValue p(UniValue::VARR);
        p.push_back(seeds);
        rpc("startvaultstaking", p, false);
        return QString();
    } catch (...) {
        return rpcError(std::current_exception());
    }
}

void ThcToolsPage::refreshStakingKeys()
{
    // THC: new vault addresses made while staking runs (claims, protect, many receives) join the staker at once,
    // without turning staking off and on. Startvaultstaking only adds keys it does not have yet.
    try {
        if (!rpc("getvaultstakinginfo", UniValue(UniValue::VARR), false)["running"].get_bool()) return;
        startVaultStaking();
    } catch (...) {
    }
}

void ThcToolsPage::toggleStaking()
{
    if (!walletModel) return;
    if (vaultStakingOn) {
        try { rpc("stopvaultstaking", UniValue(UniValue::VARR), false); } catch (...) {}
        refresh();
        return;
    }
    WalletModel::UnlockContext ctx(walletModel->requestUnlock());
    if (!ctx.isValid()) return;
    const QString err = startVaultStaking();
    if (!err.isEmpty()) QMessageBox::warning(this, tr("Staking"), tr("Staking could not start: %1").arg(err));
    refresh();
}

void ThcToolsPage::protectCoins()
{
    if (!walletModel) return;
    try {
        // After the freeze old style coins can only move by the two step rescue.
        if (rpc("getquantumstatus", UniValue(UniValue::VARR), false)["legacy_frozen"].get_bool()) {
            rescueFrozenCoins();
            return;
        }
    } catch (...) {}
    WalletModel::UnlockContext ctx(walletModel->requestUnlock());
    if (!ctx.isValid()) return;
    try {
        UniValue lp(UniValue::VARR);
        lp.push_back(1);
        const UniValue u = rpc("listunspent", lp);
        // One to one (Tim, Dec 16): each old address keeps its own balance on its own new vault address.
        // Build 19: paid in staking pieces at that one address (see ClaimPieces).
        struct Coin { std::string txid; int vout; CAmount amount; };
        std::vector<Coin> coins;
        std::map<std::string, std::vector<size_t>> by_addr;
        std::vector<std::string> order;
        CAmount total = 0;
        for (size_t i = 0; i < u.size(); ++i) {
            const UniValue& c = u[i];
            if (c["spendable"].isBool() && !c["spendable"].get_bool()) continue;
            const std::string a = c["address"].isStr() ? c["address"].get_str() : std::string();
            if (a.empty() || IsVaultAddress(a)) continue;
            if (by_addr.find(a) == by_addr.end()) order.push_back(a);
            const CAmount v = AmountFromValue(c["amount"]);
            by_addr[a].push_back(coins.size());
            coins.push_back(Coin{c["txid"].get_str(), c["vout"].getInt<int>(), v});
            total += v;
        }
        if (order.empty()) {
            QMessageBox::information(this, tr("Protect your coins"),
                tr("Every confirmed coin in this wallet is already in your vault. Coins that just arrived can be moved after one confirmation."));
            return;
        }
        if (QMessageBox::question(this, tr("Protect your coins"),
                tr("Move %1 THC from %2 address(es) into your vault?\n\nEach address gets its own vault address and keeps its own balance; "
                   "nothing is combined. Big balances arrive as staking pieces of about 10,000 THC at that same address, so after a "
                   "win only one piece rests. The coins stay in this wallet. A small network fee comes out of each address.")
                    .arg(fmtThc(total / 1e8, 8)).arg((int)order.size())) != QMessageBox::Yes) return;
        // Transactions under the size limit; each address pays its own fee share (see ClaimFee).
        std::vector<std::pair<std::string, std::vector<size_t>>> groups;
        std::vector<CAmount> amounts;
        for (const Coin& c : coins) amounts.push_back(c.amount);
        for (const std::string& a : order) groups.emplace_back(a, by_addr[a]);
        const auto plan = PlanClaimParts(groups, amounts);
        std::map<std::string, std::string> vault_for;
        QStringList txids;
        QString err;
        int left = 0;
        for (size_t n = 0; n < plan.size() && err.isEmpty(); ++n) {
            std::vector<std::pair<std::string, int>> ins;
            std::vector<std::pair<std::string, CAmount>> outs;
            for (const ClaimSlice& sl : plan[n]) {
                const CAmount fee = ClaimFee(sl.idx.size(), ClaimPieces(sl.sum), outs.empty());
                if (sl.sum <= fee + 1000) { ++left; continue; }
                std::string& vaddr = vault_for[sl.key];
                if (vaddr.empty()) {
                    UniValue lab(UniValue::VARR);
                    lab.push_back(ClaimLabel(sl.key));
                    vaddr = rpc("getnewvaultaddress", lab).get_str();
                }
                for (size_t i : sl.idx) ins.emplace_back(coins[i].txid, coins[i].vout);
                AddPieces(outs, vaddr, sl.sum - fee, sl.sum);
            }
            if (outs.empty()) continue;
            try {
                const std::string raw = BuildClaimTx(ins, outs);
                UniValue sp(UniValue::VARR);
                sp.push_back(raw);
                const UniValue signedtx = rpc("signrawtransactionwithwallet", sp);
                if (!signedtx["complete"].get_bool()) throw std::runtime_error("a coin could not be signed");
                UniValue snd(UniValue::VARR);
                snd.push_back(signedtx["hex"].get_str());
                txids << QString::fromStdString(rpc("sendrawtransaction", snd, false).get_str());
            } catch (...) {
                err = rpcError(std::current_exception());
            }
        }
        if (!err.isEmpty() && txids.isEmpty()) throw std::runtime_error(err.toStdString());
        QString msg = tr("Done. %1 address(es) are moving into their own vault addresses and will show after the next block.").arg((int)vault_for.size());
        if (txids.size() > 1) msg += tr("\n\nThis wallet had many coins, so they moved in %1 transactions.").arg(txids.size());
        if (left > 0) msg += tr("\n\n%1 address(es) hold less than their own network fee and were left where they are.").arg(left);
        if (!err.isEmpty()) msg += tr("\n\nSome coins did not move yet: %1\nPress the button again to move the rest.").arg(err);
        refreshStakingKeys();
        QMessageBox::information(this, tr("Protect your coins"), msg);
        showBackupPrompt();
    } catch (...) {
        QMessageBox::warning(this, tr("Protect your coins"), tr("The move did not go through: %1").arg(rpcError(std::current_exception())));
    }
    refresh();
}

void ThcToolsPage::showBackupPrompt(bool afterMove)
{
    if (!walletModel) return;
    QSettings st;
    const QString w = walletModel->getWalletName();
    if (afterMove) st.setValue("thcLastVaultMove/" + w, QDateTime::currentSecsSinceEpoch());
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Back up now"), &v);
    auto* text = new QLabel(afterMove
        ? tr("<b>Your coins are now protected by your new wallet's keys, not your old wallet. Back up now.</b><br><br>"
             "Save a backup file, or write down your 24 words. Either one brings back every vault coin, all change and all staking rewards. "
             "Keep your old wallet.dat until the move is confirmed and your backup is saved.<br><br>"
             "Nobody from HempCoin will ever ask for your wallet file, keys or 24 words.")
        : tr("Save a backup file, or write down your 24 words. Either one brings back every vault coin, all change and all staking rewards. "
             "Keep it off this computer.<br><br>Nobody from HempCoin will ever ask for your wallet file, keys or 24 words."));
    text->setWordWrap(true);
    v->addWidget(text);
    auto* row = new QHBoxLayout;
    auto* fileBtn = new QPushButton(tr("Save Backup File"));
    auto* wordsBtn = new QPushButton(tr("Write Down 24 Words"));
    auto* laterBtn = new QPushButton(tr("Later"));
    for (auto* b : {fileBtn, wordsBtn}) b->setObjectName("thcAction");
    row->addWidget(fileBtn); row->addWidget(wordsBtn); row->addStretch(); row->addWidget(laterBtn);
    v->addLayout(row);
    connect(laterBtn, &QPushButton::clicked, d, &QDialog::reject);
    connect(fileBtn, &QPushButton::clicked, d, [=, this] {
        const QString path = QFileDialog::getSaveFileName(d, tr("Save wallet backup"), QDir::homePath() + "/hempcoin-wallet-backup.dat",
                                                          tr("Wallet backup (*.dat)"));
        if (path.isEmpty()) return;
        try {
            UniValue p(UniValue::VARR);
            p.push_back(path.toStdString());
            rpc("backupwallet", p);
            backupDone(d);
        } catch (...) {
            QMessageBox::warning(d, tr("Back up"), tr("The backup was not saved: %1").arg(rpcError(std::current_exception())));
        }
    });
    connect(wordsBtn, &QPushButton::clicked, d, [=, this] {
        WalletModel::UnlockContext ctx(walletModel->requestFreshUnlock(d)); // always asks, even while kept unlocked
        if (!ctx.isValid()) return;
        QString words;
        try {
            words = QString::fromStdString(rpc("getvaultphrase", UniValue(UniValue::VARR)).get_str());
        } catch (...) {
            QMessageBox::warning(d, tr("24 words"), rpcError(std::current_exception()));
            return;
        }
        const QStringList list = words.split(' ', Qt::SkipEmptyParts);
        if (QMessageBox::warning(d, tr("Your 24 words"),
                tr("Make sure nobody can see your screen. Write these words on paper, in order. Never type them into a website, chat or email."),
                QMessageBox::Ok | QMessageBox::Cancel) != QMessageBox::Ok) return;
        QString shown;
        for (int i = 0; i < list.size(); ++i) shown += QString("%1. %2%3").arg(i + 1).arg(list[i]).arg(i % 4 == 3 ? "\n" : "    ");
        QMessageBox::information(d, tr("Your 24 words"), shown + tr("\nPress OK when they are written down. Next you type 3 of them back."));
        // Check 3 words so a wrong copy is caught while the wallet still works.
        QList<int> pick;
        while (pick.size() < 3 && list.size() >= 3) { int i = QRandomGenerator::global()->bounded(list.size()); if (!pick.contains(i)) pick << i; }
        std::sort(pick.begin(), pick.end());
        for (int i : pick) {
            bool ok = false;
            const QString typed = QInputDialog::getText(d, tr("Check your words"), tr("Type word number %1 from your paper:").arg(i + 1),
                                                        QLineEdit::Normal, QString(), &ok).trimmed().toLower();
            if (!ok) return;
            if (typed != list[i].toLower()) {
                QMessageBox::warning(d, tr("Check your words"), tr("Word %1 does not match. Please check your paper and try again.").arg(i + 1));
                return;
            }
        }
        backupDone(d);
    });
    d->exec();
    refresh();
}

void ThcToolsPage::backupDone(QDialog* d)
{
    QSettings st;
    const QString w = walletModel->getWalletName();
    const bool first = st.value("thcLastBackup/" + w, 0).toLongLong() == 0;
    st.setValue("thcLastBackup/" + w, QDateTime::currentSecsSinceEpoch());
    QMessageBox::information(d, tr("Backed up"), tr("Backup saved. Keep it somewhere safe, off this computer."));
    d->accept();
    // Offer a password once, never force it.
    if (first && walletModel->getEncryptionStatus() == WalletModel::Unencrypted &&
        QMessageBox::question(this, tr("Add a password?"),
            tr("A password stops anyone who gets this computer from sending your coins.\n\nIf you forget it, coins outside your vault are lost, "
               "and only your 24 words can bring back your vault coins. Add a password now?")) == QMessageBox::Yes) {
        AskPassphraseDialog dlg(AskPassphraseDialog::Encrypt, this);
        dlg.setModel(walletModel);
        dlg.exec();
    }
}

void ThcToolsPage::restoreFromWords()
{
    interfaces::Node* node = walletModel ? &walletModel->node() : clientModel ? &clientModel->node() : nullptr;
    if (!node) return;
    bool ok = false;
    const QString words = QInputDialog::getMultiLineText(this, tr("Restore from 24 words"),
        tr("Type your 24 words, in order, separated by spaces. They restore your vault coins into a new wallet on this computer: "
           "your vaults, maximum safety (hash) vaults and guarded vaults.\n\nVaults made with the Quantum Vault tool have their own seed and are not part of these words."),
        QString(), &ok).simplified().toLower();
    if (!ok || words.isEmpty()) return;
    if (words.split(' ').size() != 24) { QMessageBox::warning(this, tr("Restore"), tr("That is not 24 words.")); return; }
    // THC: finding coins from 24 words reads the whole chain. A wallet that saves disk space has deleted old blocks.
    try {
        const UniValue bi = node->executeRpc("getblockchaininfo", UniValue(UniValue::VARR), "");
        if (bi["pruned"].isBool() && bi["pruned"].get_bool() && bi["pruneheight"].isNum() && bi["pruneheight"].getInt<int>() > 0) {
            QMessageBox::information(this, tr("Restore"),
                tr("This wallet saves disk space, so it no longer has the old blocks needed to find coins from 24 words.\n\n"
                   "Open Settings, Options, Main, untick \"Prune block storage\", restart, and let the full chain download. "
                   "Then restore again. Your words were not saved."));
            return;
        }
    } catch (...) {
    }
    const QString name = "restored-" + QDateTime::currentDateTime().toString("yyyyMMdd-HHmm");
    // Runs off the screen thread: loading a new wallet waits on the screen thread, so a call from here would freeze.
    QPointer<ThcToolsPage> guard(this);
    QApplication::setOverrideCursor(Qt::WaitCursor);
    std::thread([node, guard, name, w = words.toStdString()] {
        QString result, err;
        try {
            UniValue cw(UniValue::VARR);
            cw.push_back(name.toStdString()); cw.push_back(false); cw.push_back(true); // name, disable_private_keys, blank
            node->executeRpc("createwallet", cw, "");
            const std::string uri = "/wallet/" + QUrl::toPercentEncoding(name).toStdString();
            UniValue rp(UniValue::VARR);
            rp.push_back(w);
            const UniValue first = node->executeRpc("restorevaultphrase", rp, uri);
            node->executeRpc("rescanblockchain", UniValue(UniValue::VARR), uri);
            result = QString::fromStdString(first.isStr() ? first.get_str() : first.write());
            // Guarded vaults come back from their recovery records during the scan. Scan once more so coins paid
            // to one before its record was written are found too.
            int guarded = 0;
            try {
                const UniValue g = node->executeRpc("listguardedvaults", UniValue(UniValue::VARR), uri);
                guarded = g["owned"].size();
            } catch (...) {}
            if (guarded > 0) {
                node->executeRpc("rescanblockchain", UniValue(UniValue::VARR), uri);
                result += "\n\n" + tr("%n guarded vault(s) came back too.", "", guarded);
            }
        } catch (const UniValue& obj) {
            const UniValue& m = obj.find_value("message");
            err = m.isStr() ? QString::fromStdString(m.get_str()) : QString::fromStdString(obj.write());
        } catch (const std::exception& e) {
            err = QString::fromStdString(e.what());
        }
        QMetaObject::invokeMethod(qApp, [guard, name, result, err] {
            QApplication::restoreOverrideCursor();
            if (!guard) return;
            if (!err.isEmpty()) {
                QMessageBox::warning(guard, tr("Restore"), tr("The restore did not work: %1").arg(err));
                return;
            }
            QMessageBox::information(guard, tr("Restored"),
                tr("Your vault is restored into the wallet \"%1\". Pick it in the wallet list at the top to see your coins.\n\nFirst vault address: %2\n"
                   "Check it matches your records.").arg(name, result));
        }, Qt::QueuedConnection);
    }).detach();
}

QString ThcToolsPage::sendAllInBatches(const UniValue& inputs, int batch, const std::string& addr, const QString& title, QStringList& txids)
{
    const int total = inputs.size();
    const int parts = (total + batch - 1) / batch;
    QProgressDialog progress(title, QString(), 0, parts, this);
    progress.setWindowModality(Qt::WindowModal);
    progress.setMinimumDuration(0);
    for (int part = 0; part < parts; ++part) {
        progress.setValue(part);
        progress.setLabelText(tr("%1\nPart %2 of %3").arg(title).arg(part + 1).arg(parts));
        QCoreApplication::processEvents();
        UniValue chunk(UniValue::VARR);
        for (int i = part * batch; i < std::min(total, (part + 1) * batch); ++i) chunk.push_back(inputs[i]);
        UniValue recipients(UniValue::VARR);
        recipients.push_back(addr);
        UniValue opts(UniValue::VOBJ);
        opts.pushKV("inputs", chunk);
        UniValue p(UniValue::VARR);
        p.push_back(recipients);
        p.push_back(NullUniValue); // conf_target
        p.push_back(NullUniValue); // estimate_mode
        p.push_back(UniValue(450)); // fee rate in sat/vB, just above the network minimum
        p.push_back(opts);
        try {
            const UniValue r = rpc("sendall", p);
            if (r["txid"].isStr()) txids << QString::fromStdString(r["txid"].get_str());
        } catch (...) {
            progress.setValue(parts);
            return rpcError(std::current_exception());
        }
    }
    progress.setValue(parts);
    return QString();
}

void ThcToolsPage::combineVaultCoins()
{
    if (!walletModel) return;
    WalletModel::UnlockContext ctx(walletModel->requestUnlock());
    if (!ctx.isValid()) return;
    try {
        UniValue lp(UniValue::VARR);
        lp.push_back(1);
        const UniValue u = rpc("listunspent", lp);
        // One to one (Tim, Dec 16): coins are only combined with coins at the SAME vault address, and go back to that
        // address, so every address keeps its own balance.
        std::map<std::string, UniValue> by_addr;
        int small = 0;
        for (size_t i = 0; i < u.size(); ++i) {
            const UniValue& c = u[i];
            if (c["spendable"].isBool() && !c["spendable"].get_bool()) continue;
            const std::string a = c["address"].isStr() ? c["address"].get_str() : std::string();
            if (!IsVaultAddress(a)) continue;
            // Leave staking pieces alone: combining them back into one big coin would undo stake splitting.
            if (c["amount"].isNum() && c["amount"].get_real() >= 1000) continue;
            UniValue in(UniValue::VOBJ);
            in.pushKV("txid", c["txid"].get_str());
            in.pushKV("vout", c["vout"].getInt<int>());
            auto it = by_addr.find(a);
            if (it == by_addr.end()) it = by_addr.emplace(a, UniValue(UniValue::VARR)).first;
            it->second.push_back(in);
            ++small;
        }
        int addrs = 0;
        for (const auto& [a, ins] : by_addr) if (ins.size() >= 2) ++addrs;
        if (addrs == 0) {
            QMessageBox::information(this, tr("Combine coins"), tr("Your vault has nothing to combine. Only small coins at the same address are combined, "
                                                                 "and coins of 1,000 THC or more are left as they are, because big coins stake better as separate pieces."));
            return;
        }
        if (QMessageBox::question(this, tr("Combine coins"),
                tr("Combine small coins at %1 vault address(es)?\n\nEach address only combines its own coins and keeps them; nothing moves between addresses. "
                   "Use this when a payment fails because it needs too many coins at once. Coins of 1,000 THC or more are left as they are. "
                   "Combined coins rest about 4.4 hours before they can stake again. A small network fee applies.").arg(addrs)) != QMessageBox::Yes) return;
        QStringList txids;
        QString err;
        // A vault coin weighs 3,903 units, so about 90 fit in one standard transaction.
        for (const auto& [a, ins] : by_addr) {
            if (ins.size() < 2) continue;
            err = sendAllInBatches(ins, 90, a, tr("Combining your vault coins"), txids);
            if (!err.isEmpty()) break;
        }
        if (!err.isEmpty() && txids.isEmpty()) throw std::runtime_error(err.toStdString());
        QMessageBox::information(this, tr("Combine coins"),
            err.isEmpty() ? tr("Done. Your coins are combined in %1 transaction(s) and show after the next block.").arg(txids.size())
                          : tr("Partly done (%1 transactions). The rest did not combine yet: %2").arg(txids.size()).arg(err));
    } catch (...) {
        QMessageBox::warning(this, tr("Combine coins"), tr("Combining did not go through: %1").arg(rpcError(std::current_exception())));
    }
    refresh();
}

// THC build 22: hash vaults (thc1r) held by the wallet, from the same master seed as the 24 words.
// ---- THC names (build 22): tim.thc ----

static std::string abiWord(uint64_t v)
{
    char buf[17];
    snprintf(buf, sizeof(buf), "%016llx", (unsigned long long)v);
    return std::string(48, '0') + buf;
}

static std::string abiBytes(const std::string& hexData)
{
    std::string out = abiWord(hexData.size() / 2) + hexData;
    if (out.size() % 64) out += std::string(64 - out.size() % 64, '0');
    return out;
}

static std::string abiStr(const std::string& s)
{
    return abiBytes(HexStr(std::span<const unsigned char>((const unsigned char*)s.data(), s.size())));
}

//! QSettings key for a per network, per wallet list of names.
static QString namesKey(const char* prefix, WalletModel* wm)
{
    return QString::fromLatin1(prefix) + "/" + QString::fromStdString(ChainTypeToString(Params().GetChainType())) + "/" +
           (wm ? wm->getWalletName() : QString());
}

static uint64_t abiOutWord(const std::string& outHex, size_t word)
{
    if (outHex.size() < (word + 1) * 64) return 0;
    return std::stoull(outHex.substr(word * 64 + 48, 16), nullptr, 16);
}

void ThcToolsPage::thcNames()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("THC names"), &v);
    d->setMinimumWidth(700);
    // Grow to fit when rows appear (the wrapped text needs its height for the dialog's width).
    auto fit = [d, v]() {
        v->activate();
        const int h = v->hasHeightForWidth() ? v->heightForWidth(d->width()) : v->sizeHint().height();
        d->resize(std::max(d->width(), 700), std::max(h, d->minimumSizeHint().height()));
    };
    v->addWidget(wrapLabel(tr(
        "<p><b>Get a name people can pay, like tim.thc.</b> Anyone can type it in Send instead of a long "
        "address.</p>"
        "<p>Names are paid by the year, up to 10 years at once. Shorter names cost more. The fee is locked in the names contract "
        "forever: nobody receives it, not even the HempCoin team. If a name runs out, you have 90 days to renew before others can take it.</p>"
        "<p>Names are public: anyone can see which vault a name pays. Pick a name that is not your full name if you want to stay private.</p>")));
    // Build 23: one click network setup (done once by the project) and one click reserved names.
    auto* setupBox = new QWidget;
    auto* sbl = new QVBoxLayout(setupBox);
    sbl->setContentsMargins(0, 0, 0, 0);
    auto* setupText = wrapLabel("");
    auto* vaultBox = new QComboBox;
    auto* setupBtn = new QPushButton(tr("Set Up THC Names"));
    auto* srow = new QHBoxLayout;
    srow->addWidget(vaultBox, 1);
    srow->addWidget(setupBtn);
    auto* projectLink = new QPushButton(tr("Project setup (HempCoin team only)"));
    projectLink->setObjectName("ghost");
    sbl->addWidget(setupText);
    sbl->addWidget(projectLink, 0, Qt::AlignLeft);
    sbl->addLayout(srow);
    v->addWidget(setupBox);
    setupBox->hide();
    auto* resBox = new QWidget;
    auto* rbl = new QVBoxLayout(resBox);
    rbl->setContentsMargins(0, 0, 0, 0);
    v->addWidget(resBox);
    resBox->hide();
    auto* row = new QHBoxLayout;
    auto* nameEdit = new QLineEdit;
    nameEdit->setPlaceholderText(tr("Name, for example tim"));
    auto* yearsBox = new QSpinBox;
    yearsBox->setRange(1, 10);
    yearsBox->setSuffix(tr(" year(s)"));
    auto* checkBtn = new QPushButton(tr("Check"));
    row->addWidget(nameEdit, 1);
    row->addWidget(yearsBox);
    row->addWidget(checkBtn);
    v->addLayout(row);
    auto* info = wrapLabel("");
    v->addWidget(info);
    auto* regBtn = new QPushButton(tr("Register"));
    auto* renewBtn = new QPushButton(tr("Renew"));
    renewBtn->setObjectName("ghost");
    auto* acts = new QHBoxLayout;
    acts->addWidget(regBtn);
    acts->addWidget(renewBtn);
    acts->addStretch();
    v->addLayout(acts);
    auto* autoBox = new QCheckBox(tr("Renew automatically (1 year at a time, when under 60 days are left)"));
    autoBox->setChecked(true);
    v->addWidget(autoBox);
    autoBox->hide();
    // Owner only
    auto* ownerBox = new QWidget;
    auto* ob = new QGridLayout(ownerBox);
    ob->setContentsMargins(0, 0, 0, 0);
    auto* targetEdit = new QLineEdit;
    targetEdit->setPlaceholderText(tr("New address for payments (blank: a new vault address of this wallet)"));
    auto* targetBtn = new QPushButton(tr("Change Where It Pays"));
    targetBtn->setObjectName("ghost");
    auto* giveEdit = new QLineEdit;
    giveEdit->setPlaceholderText(tr("Vault address (thc1z) of the new owner"));
    auto* giveBtn = new QPushButton(tr("Give This Name Away"));
    giveBtn->setObjectName("ghost");
    ob->addWidget(targetEdit, 0, 0);
    ob->addWidget(targetBtn, 0, 1);
    ob->addWidget(giveEdit, 1, 0);
    ob->addWidget(giveBtn, 1, 1);
    v->addWidget(ownerBox);
    auto* mineLbl = wrapLabel("");
    v->addWidget(mineLbl);
    auto* st = wrapLabel("");
    v->addWidget(st);
    regBtn->hide(); renewBtn->hide(); ownerBox->hide();

    // Per network and wallet, so testnet names never show in a mainnet list.
    const QString settingsKey = namesKey("thcNames", walletModel);
    const QString autoKey = namesKey("thcNamesAuto", walletModel);
    struct State { std::string key, registry, ownerVault, price; bool registered{false}; std::function<void()> refreshReserved; };
    auto S = std::make_shared<State>();

    auto registry = [this]() -> std::string {
        UniValue p(UniValue::VARR);
        p.push_back("thc");
        const UniValue r = rpc("resolvename", p, false);
        return r.exists("registry") ? r["registry"].get_str() : std::string();
    };
    auto contractCall = [this, S](const std::string& data) -> std::string {
        UniValue p(UniValue::VARR);
        p.push_back(S->registry);
        p.push_back(data);
        const UniValue r = rpc("callcontract", p, false);
        if (r["executionResult"]["excepted"].get_str() != "None") throw std::runtime_error("The names contract refused this.");
        return r["executionResult"]["output"].get_str();
    };
    auto satsToThc = [](uint64_t sats) {
        return QString::fromStdString(strprintf("%d.%08d", sats / 100000000, sats % 100000000));
    };
    auto showMine = [=, this]() {
        QStringList names = QSettings().value(settingsKey).toStringList();
        if (names.isEmpty()) { mineLbl->setText(""); return; }
        QStringList lines;
        for (const QString& n : names) {
            try {
                UniValue p(UniValue::VARR);
                p.push_back(n.toStdString());
                const UniValue r = rpc("resolvename", p, false);
                if (r["status"].get_str() == "registered")
                    lines << tr("%1, paid until %2").arg(n + ".thc", QDateTime::fromSecsSinceEpoch(r["expires"].getInt<int64_t>()).date().toString(Qt::ISODate));
                else if (r["status"].get_str() == "expired")
                    lines << tr("<span style='color:#c05000'>%1 ran out; renew it by %2</span>").arg(n + ".thc", QDateTime::fromSecsSinceEpoch(r["grace_until"].getInt<int64_t>()).date().toString(Qt::ISODate));
                else
                    lines << tr("%1 (not active yet: a new name shows after the next block)").arg(n + ".thc");
            } catch (...) {}
        }
        mineLbl->setText("<b>" + tr("My names") + "</b><br>" + lines.join("<br>"));
    };
    auto setAuto = [=](const std::string& key, bool on) {
        QStringList names = QSettings().value(autoKey).toStringList();
        const QString k = QString::fromStdString(key);
        names.removeAll(k);
        if (on) names << k;
        QSettings().setValue(autoKey, names);
    };
    auto remember = [=](const std::string& key) {
        QStringList names = QSettings().value(settingsKey).toStringList();
        if (!names.contains(QString::fromStdString(key))) { names << QString::fromStdString(key); QSettings().setValue(settingsKey, names); }
    };

    auto check = [=, this]() {
        regBtn->hide(); renewBtn->hide(); ownerBox->hide(); autoBox->hide(); st->setText("");
        try {
            std::string typed = nameEdit->text().trimmed().toStdString();
            if (typed.find('.') == std::string::npos) typed += ".thc";
            UniValue p(UniValue::VARR);
            p.push_back(typed);
            const UniValue r = rpc("resolvename", p, false);
            const std::string status = r["status"].get_str();
            if (status == "invalid") { info->setText(tr("Names are 3 to 32 letters or numbers. A single hyphen is allowed inside.")); return; }
            if (status == "no_registry") { info->setText(tr("THC names are not available on this network yet.")); return; }
            S->registry = r["registry"].get_str();
            S->key = r["name"].get_str().substr(0, r["name"].get_str().size() - 4);
            const std::string price = contractCall("19b989a0" + abiWord(0x40) + abiWord(yearsBox->value()) + abiStr(S->key));
            S->price = satsToThc(abiOutWord(price, 0)).toStdString();
            const QString nm = QString::fromStdString(S->key) + ".thc";
            const QString priceText = fmtThc(QString::fromStdString(S->price).toDouble());
            if (status == "reserved") {
                S->registered = false;
                UniValue rp(UniValue::VARR);
                rp.push_back(r["reserved_for"].get_str());
                S->ownerVault = rpc("findvaultbyid", rp).get_str();
                if (S->ownerVault.empty()) {
                    info->setText(tr("<b>%1 is reserved</b> for another wallet.").arg(nm));
                    return;
                }
                info->setText(tr("<b style='color:%1'>%2 is reserved for this wallet.</b> Register it at the normal price: %3 year(s) cost %4 THC.")
                                  .arg(C_G300, nm).arg(yearsBox->value()).arg(priceText));
                regBtn->show();
                autoBox->setChecked(true);
                autoBox->show();
                return;
            }
            if (status == "expired") {
                S->registered = true;
                UniValue ep(UniValue::VARR);
                ep.push_back(r["owner"].get_str());
                S->ownerVault = rpc("findvaultbyid", ep).get_str();
                const QString ranOut = QDateTime::fromSecsSinceEpoch(r["expires"].getInt<int64_t>()).date().toString(Qt::ISODate);
                const QString until = QDateTime::fromSecsSinceEpoch(r["grace_until"].getInt<int64_t>()).date().toString(Qt::ISODate);
                if (S->ownerVault.empty()) {
                    info->setText(tr("<b>%1 ran out on %2.</b> Its owner can still renew it until %3; after that anyone can register it.").arg(nm, ranOut, until));
                } else {
                    info->setText(tr("<b style='color:#c05000'>%1 ran out on %2 and pays nobody right now.</b> It is still yours: renew it by %3 "
                                     "or anyone can take it.").arg(nm, ranOut, until));
                    renewBtn->setText(tr("Renew %1 year(s) for %2 THC").arg(yearsBox->value()).arg(priceText));
                    renewBtn->show();
                    remember(S->key);
                    const QSignalBlocker block(autoBox);
                    autoBox->setChecked(QSettings().value(autoKey).toStringList().contains(QString::fromStdString(S->key)));
                    autoBox->show();
                }
                fit();
                return;
            }
            S->ownerVault.clear();
            if (status == "free") {
                S->registered = false;
                info->setText(tr("<b style='color:%1'>%2 is free.</b> %3 year(s) cost %4 THC.")
                                  .arg(C_G300, nm).arg(yearsBox->value()).arg(priceText));
                regBtn->show();
                autoBox->setChecked(true);
                autoBox->show();
                return;
            }
            S->registered = true;
            UniValue idp(UniValue::VARR);
            idp.push_back(r["owner"].get_str());
            S->ownerVault = rpc("findvaultbyid", idp).get_str();
            const QString until = QDateTime::fromSecsSinceEpoch(r["expires"].getInt<int64_t>()).date().toString(Qt::ISODate);
            info->setText(tr("<b>%1</b> pays %2<br>Paid until %3. %4")
                              .arg(nm, QString::fromStdString(r["address"].get_str()), until,
                                   S->ownerVault.empty() ? tr("Someone else owns it.") : tr("<b style='color:%1'>This wallet owns it.</b>").arg(C_G300)));
            renewBtn->setText(tr("Renew %1 year(s) for %2 THC").arg(yearsBox->value()).arg(priceText));
            renewBtn->show();
            if (!S->ownerVault.empty()) {
                ownerBox->show();
                remember(S->key);
                const QSignalBlocker block(autoBox);
                autoBox->setChecked(QSettings().value(autoKey).toStringList().contains(QString::fromStdString(S->key)));
                autoBox->show();
            }
            showMine();
        } catch (...) {
            info->setText(rpcError(std::current_exception()));
        }
        fit();
    };
    connect(autoBox, &QCheckBox::toggled, d, [=](bool on) {
        if (S->registered && !S->ownerVault.empty()) setAuto(S->key, on);   // owned names: the box is the setting itself
    });
    connect(checkBtn, &QPushButton::clicked, d, check);
    connect(nameEdit, &QLineEdit::returnPressed, d, check);
    connect(yearsBox, qOverload<int>(&QSpinBox::valueChanged), d, [=] { if (!S->key.empty()) check(); });

    // Sends a call to the names contract. sender empty: the wallet's largest vault pays (and becomes the owner on register).
    auto send = [=, this](const QString& what, const std::string& data, const std::string& amount, const std::string& sender) {
        if (QMessageBox::question(d, tr("THC names"), what) != QMessageBox::Yes) return false;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return false;
        try {
            UniValue p(UniValue::VARR);
            p.push_back(S->registry);
            p.push_back(data);
            p.push_back(amount);
            p.push_back(300000);
            p.push_back(UniValue());
            if (!sender.empty()) p.push_back(sender);
            const UniValue r = rpc("sendtocontract", p);
            st->setText(tr("<b style='color:%1'>Sent.</b> It shows after the next block (about half a minute). Transaction %2")
                            .arg(C_G300, QString::fromStdString(r["txid"].get_str())));
            return true;
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
            return false;
        }
    };
    // Owner actions are paid from the owner vault itself. Normal sends can empty it, so offer a small top up first.
    auto ownerReady = [=, this]() -> bool {
        try {
            UniValue addrs(UniValue::VARR);
            addrs.push_back(S->ownerVault);
            UniValue p(UniValue::VARR);
            p.push_back(1);
            p.push_back(9999999);
            p.push_back(addrs);
            if (rpc("listunspent", p).size() > 0) return true;
            if (QMessageBox::question(d, tr("THC names"),
                    tr("The vault that owns this name (%1) has no coins right now, and changes to a name are paid from it.\n\n"
                       "Send 1 THC from this wallet to it now? Then try again after the next block (about half a minute).")
                        .arg(QString::fromStdString(S->ownerVault))) != QMessageBox::Yes) return false;
            WalletModel::UnlockContext ctx(walletModel->requestUnlock());
            if (!ctx.isValid()) return false;
            UniValue sp(UniValue::VARR);
            sp.push_back(S->ownerVault);
            sp.push_back("1.00000000");
            rpc("sendtoaddress", sp);
            st->setText(tr("Sent 1 THC to the owner vault. Try again after the next block."));
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
        }
        return false;
    };
    auto newVaultScript = [this](const std::string& label) {
        UniValue lab(UniValue::VARR);
        lab.push_back(label);
        const std::string addr = rpc("getnewvaultaddress", lab).get_str();
        UniValue p(UniValue::VARR);
        p.push_back(addr);
        return rpc("getaddressinfo", p)["scriptPubKey"].get_str();
    };
    auto scriptOf = [this](const QString& address) -> std::string {
        UniValue p(UniValue::VARR);
        p.push_back(address.trimmed().toStdString());
        const UniValue r = rpc("validateaddress", p, false);
        if (!r["isvalid"].get_bool()) throw std::runtime_error("That address is not valid.");
        return r["scriptPubKey"].get_str();
    };

    connect(regBtn, &QPushButton::clicked, d, [=, this] {
        const QString nm = QString::fromStdString(S->key) + ".thc";
        try {
            const std::string target = newVaultScript("name " + S->key + ".thc");
            const std::string data = "b673b1a1" + abiWord(0x60) + abiWord(0x60 + 32 + ((S->key.size() + 31) / 32) * 32) +
                                     abiWord(yearsBox->value()) + abiStr(S->key) + abiBytes(target);
            if (send(tr("Register %1 for %2 year(s)?\n\nCost: %3 THC, locked forever in the names contract.\n"
                        "Payments to %1 will go to a new vault address in this wallet. %4")
                         .arg(nm).arg(yearsBox->value()).arg(QString::fromStdString(S->price))
                         .arg(S->ownerVault.empty() ? tr("Your largest vault pays and becomes the owner.")
                                                    : tr("The vault it is reserved for pays and becomes the owner.")),
                     data, S->price, S->ownerVault)) {
                remember(S->key);
                setAuto(S->key, autoBox->isChecked());
                regBtn->hide();
                showMine();
                QTimer::singleShot(40000, d, [=] { check(); if (S->refreshReserved) S->refreshReserved(); });
            }
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
        }
    });
    connect(renewBtn, &QPushButton::clicked, d, [=] {
        const std::string data = "acf1a841" + abiWord(0x40) + abiWord(yearsBox->value()) + abiStr(S->key);
        send(tr("Renew %1.thc for %2 year(s) for %3 THC?").arg(QString::fromStdString(S->key)).arg(yearsBox->value()).arg(QString::fromStdString(S->price)),
             data, S->price, "");
    });
    connect(targetBtn, &QPushButton::clicked, d, [=, this] {
        if (!ownerReady()) return;
        try {
            const std::string target = targetEdit->text().trimmed().isEmpty() ? newVaultScript("name " + S->key + ".thc") : scriptOf(targetEdit->text());
            const std::string data = "307afc99" + abiWord(0x40) + abiWord(0x40 + 32 + ((S->key.size() + 31) / 32) * 32) + abiStr(S->key) + abiBytes(target);
            send(tr("Change where %1.thc pays?").arg(QString::fromStdString(S->key)), data, "0", S->ownerVault);
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
        }
    });
    connect(giveBtn, &QPushButton::clicked, d, [=, this] {
        if (!ownerReady()) return;
        try {
            const std::string spk = scriptOf(giveEdit->text());
            if (spk.size() != 68 || spk.compare(0, 4, "5220") != 0) throw std::runtime_error("The new owner must be a vault address (thc1z).");
            const std::string data = "fbf58b3e" + abiWord(0x40) + std::string(24, '0') + spk.substr(4, 40) + abiStr(S->key);
            send(tr("Give %1.thc to %2?\n\nThe new owner controls it from then on. This cannot be undone from this wallet.")
                     .arg(QString::fromStdString(S->key), giveEdit->text().trimmed()),
                 data, "0", S->ownerVault);
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
        }
    });
    // ---- Build 23: reserved names for this wallet, one click each ----
    auto showReserved = [=, this]() {
        while (QLayoutItem* it = rbl->takeAt(0)) {
            if (it->widget()) it->widget()->deleteLater();
            delete it;
        }
        int found = 0;
        for (const char* nm : THC_NAMES_RESERVED) {
            try {
                const std::string key(nm);
                UniValue p(UniValue::VARR);
                p.push_back(key + ".thc");
                const UniValue r = rpc("resolvename", p, false);
                if (r["status"].get_str() != "reserved") continue;
                UniValue fp(UniValue::VARR);
                fp.push_back(r["reserved_for"].get_str());
                if (rpc("findvaultbyid", fp).get_str().empty()) continue;   // held for another wallet
                S->registry = r["registry"].get_str();
                const uint64_t sats = abiOutWord(contractCall("19b989a0" + abiWord(0x40) + abiWord(1) + abiStr(key)), 0);
                auto* w = new QWidget;
                auto* h = new QHBoxLayout(w);
                h->setContentsMargins(0, 0, 0, 0);
                h->addWidget(new QLabel(tr("<b>%1.thc</b> is held for this wallet").arg(QString::fromStdString(key))), 1);
                auto* b = new QPushButton(tr("Get %1.thc for %2 THC a year").arg(QString::fromStdString(key), fmtThc(sats / 1e8)));
                h->addWidget(b);
                connect(b, &QPushButton::clicked, d, [=] {
                    nameEdit->setText(QString::fromStdString(key));
                    yearsBox->setValue(1);
                    check();
                    if (regBtn->isVisible()) regBtn->click();
                });
                rbl->addWidget(w);
                ++found;
            } catch (...) {}
        }
        if (found) rbl->insertWidget(0, wrapLabel(tr("<b>Your reserved names.</b> One click each registers it for 1 year "
                                                     "(for more years, type the name below and pick the years).")));
        resBox->setVisible(found > 0);
        fit();
    };
    S->refreshReserved = showReserved;
    connect(d, &QObject::destroyed, d, [S] { S->refreshReserved = nullptr; });

    // ---- Build 23: set up THC names on a network that has none yet (the project does this once) ----
    auto fillVaults = [=, this]() -> bool {
        vaultBox->clear();
        UniValue p(UniValue::VARR);
        p.push_back(1);
        p.push_back(9999999);
        const UniValue u = rpc("listunspent", p);
        std::map<std::string, double> total;
        for (size_t i = 0; i < u.size(); ++i) {
            const UniValue& o = u[i];
            if (!o["spendable"].get_bool()) continue;
            const std::string spk = o["scriptPubKey"].get_str();
            if (spk.size() != 68 || spk.compare(0, 4, "5220") != 0) continue;   // normal thc1z vaults only
            total[o["address"].get_str()] += o["amount"].get_real();
        }
        std::vector<std::pair<double, std::string>> list;
        for (const auto& [addr, amt] : total) if (amt >= 3) list.emplace_back(amt, addr);
        std::sort(list.rbegin(), list.rend());
        for (const auto& [amt, addr] : list)
            vaultBox->addItem(tr("%1 THC ready in %2").arg(fmtThc(amt), QString::fromStdString(addr)), QString::fromStdString(addr));
        return !list.empty();
    };
    auto reservedList = []() {
        QStringList l;
        for (const char* nm : THC_NAMES_RESERVED) l << QString::fromLatin1(nm) + ".thc";
        return l.join(", ");
    };
    auto showSetup = [=, this]() {
        setupBox->show();
        mineLbl->hide();
        vaultBox->hide();
        setupBtn->hide();
        projectLink->hide();
        try {
            const int height = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>();
            const int need = Params().GetConsensus().nThcVaultValueRefundHeight;
            if (height + 1 < need) {
                setupText->setText(tr("<b>THC names are not set up on this network yet.</b> Setup opens after block %L1 (now %L2).")
                                       .arg(need - 1).arg(height));
                fit();
                return;
            }
            setupText->setText(tr("<p><b>THC names are not available on this network yet.</b> They come with a wallet update.</p>"));
            projectLink->show();
        } catch (...) {
            setupText->setText(rpcError(std::current_exception()));
        }
        fit();
    };
    // Only the project creates the names contract, once per network. A normal user who did this would only get
    // a private contract nobody else uses, so it sits behind a plain warning.
    connect(projectLink, &QPushButton::clicked, d, [=, this] {
        if (QMessageBox::warning(d, tr("Project setup"),
                tr("This is for the HempCoin team only, once per network.\n\nIf anyone else does it, they get a names contract that "
                   "nobody else uses, and their names will not work for other people.\n\nContinue?"),
                QMessageBox::Yes | QMessageBox::No, QMessageBox::No) != QMessageBox::Yes) return;
        projectLink->hide();
        try {
            QString text = tr("<p><b>Set up THC names for this network.</b> The vault you pick creates the names contract (at most about "
                              "1.6 THC of gas) and holds %1 for you. You then register them at the normal price, one click each. "
                              "Prices: %2. A price vote needs 3,000,000 THC.</p>").arg(reservedList(), QString::fromLatin1(THC_NAMES_SETTINGS));
            const bool have = fillVaults();
            if (!have) text += tr("<p>You need a vault with at least 3 THC ready (coins that just won a block rest first).</p>");
            setupText->setText(text);
            vaultBox->setVisible(have);
            setupBtn->setVisible(have);
        } catch (...) {
            setupText->setText(rpcError(std::current_exception()));
        }
        fit();
    });
    connect(setupBtn, &QPushButton::clicked, d, [=, this] {
        const QString vault = vaultBox->currentData().toString();
        if (vault.isEmpty()) return;
        if (QMessageBox::question(d, tr("Set up THC names"),
                tr("Create the THC names contract from this vault?\n\n%1\n\nIt holds %2 for you. Do this only once for the whole network.")
                    .arg(vault, reservedList())) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            UniValue p(UniValue::VARR);
            p.push_back(std::string(THC_NAMES_CREATE_CODE));
            p.push_back(4000000);
            p.push_back(UniValue());
            p.push_back(vault.toStdString());
            const UniValue r = rpc("createcontract", p);
            const std::string addr = r["address"].get_str();
            // This wallet uses it at once and after restarts (saved in settings.json); other wallets get it in the next update.
            walletModel->node().updateRwSetting("thcnamesregistry", addr);
            walletModel->node().forceSetting("thcnamesregistry", addr);
            vaultBox->hide();
            setupBtn->hide();
            setupText->setText(tr("<b style='color:%1'>Names contract sent.</b> It is ready after the next block (about half a minute); "
                                  "your reserved names then appear here.<br>Contract: %2<br>Send this contract to the developers "
                                  "so the next wallet update uses it for everyone.").arg(C_G300, QString::fromStdString(addr)));
            setupText->setTextInteractionFlags(Qt::TextSelectableByMouse);
            auto* poll = new QTimer(d);
            connect(poll, &QTimer::timeout, d, [=, this] {
                try {
                    UniValue q(UniValue::VARR);
                    q.push_back("thc");
                    if (rpc("resolvename", q, false)["status"].get_str() == "no_registry") return;
                    poll->stop();
                    setupText->setText(tr("<b style='color:%1'>THC names are live on this network.</b><br>Contract: %2<br>"
                                          "Send this contract to the developers so the next wallet update uses it for everyone.")
                                           .arg(C_G300, QString::fromStdString(addr)));
                    mineLbl->show();
                    showReserved();
                } catch (...) {}
            });
            poll->start(5000);
        } catch (...) {
            setupText->setText(rpcError(std::current_exception()));
        }
        fit();
    });
    // On open: no contract yet means the setup panel; otherwise any names held for this wallet.
    QTimer::singleShot(0, d, [=, this] {
        try {
            if (registry().empty()) showSetup();
            else showReserved();
        } catch (...) {}
    });

    // ---- Price votes: holders lock THC in the names contract (coins come back after the vote) ----
    auto* votesBtn = new QPushButton(tr("Name Price Votes"));
    votesBtn->setObjectName("ghost");
    v->addWidget(votesBtn, 0, Qt::AlignLeft);
    connect(votesBtn, &QPushButton::clicked, d, [=, this] {
        QVBoxLayout* vv;
        QDialog* vd = makeDialog(d, tr("Name price votes"), &vv);
        vd->setMinimumWidth(700);
        auto vfit = [vd, vv]() {
            vv->activate();
            const int h = vv->hasHeightForWidth() ? vv->heightForWidth(vd->width()) : vv->sizeHint().height();
            vd->resize(std::max(vd->width(), 700), std::max(h, vd->minimumSizeHint().height()));
        };
        vv->addWidget(wrapLabel(tr(
            "<p>Name prices change only by a vote of THC holders. To vote, you lock THC in the names contract for the 30 day vote. "
            "<b>Locked THC does not stake.</b> After the vote ends you take it all back.</p>"
            "<p>Rules: each price can move at most 2x up or down per vote, prices change at most once every 180 days, one vote at "
            "a time, more yes than no, and enough THC must vote. Years already paid are never changed.</p>")));
        auto* now = wrapLabel("");
        vv->addWidget(now);
        auto* amt = new QLineEdit;
        amt->setPlaceholderText(tr("THC to lock for your vote"));
        vv->addWidget(amt);
        auto* yesBtn = new QPushButton(tr("Vote Yes"));
        auto* noBtn = new QPushButton(tr("Vote No"));
        noBtn->setObjectName("ghost");
        auto* settleBtn = new QPushButton(tr("Count The Vote"));
        settleBtn->setObjectName("ghost");
        auto* backBtn = new QPushButton(tr("Take Back My THC"));
        backBtn->setObjectName("ghost");
        auto* r1 = new QHBoxLayout;
        r1->addWidget(yesBtn); r1->addWidget(noBtn); r1->addWidget(settleBtn); r1->addWidget(backBtn); r1->addStretch();
        vv->addLayout(r1);
        auto* p3e = new QLineEdit; p3e->setPlaceholderText(tr("3 letters"));
        auto* p4e = new QLineEdit; p4e->setPlaceholderText(tr("4 letters"));
        auto* p5e = new QLineEdit; p5e->setPlaceholderText(tr("5 or more"));
        auto* propBtn = new QPushButton(tr("Propose New Prices"));
        propBtn->setObjectName("ghost");
        auto* r2 = new QHBoxLayout;
        r2->addWidget(p3e); r2->addWidget(p4e); r2->addWidget(p5e); r2->addWidget(propBtn);
        vv->addLayout(r2);
        auto* vst = wrapLabel("");
        vv->addWidget(vst);

        struct VS { std::string registry; uint64_t count{0}, open{UINT64_MAX}, last{UINT64_MAX}, minProp{0}; bool lastSettled{true}; int64_t lastEnd{0}; };
        auto V = std::make_shared<VS>();
        auto ccall = [this, V](const std::string& data) {
            UniValue p(UniValue::VARR);
            p.push_back(V->registry);
            p.push_back(data);
            const UniValue r = rpc("callcontract", p, false);
            if (r["executionResult"]["excepted"].get_str() != "None") throw std::runtime_error("The names contract refused this.");
            return r["executionResult"]["output"].get_str();
        };
        auto thc = [](uint64_t sats) { return fmtThc(sats / 1e8); };
        // The vault that votes: the wallet's vault holding the most THC (its coins come back to it after the vote).
        auto voterVault = [this]() -> std::string {
            UniValue p(UniValue::VARR);
            p.push_back(1);
            const UniValue u = rpc("listunspent", p);
            std::map<std::string, double> byAddr;
            for (size_t i = 0; i < u.size(); ++i)
                if (u[i]["scriptPubKey"].get_str().rfind("5220", 0) == 0) byAddr[u[i]["address"].get_str()] += u[i]["amount"].get_real();
            std::string best; double most = -1;
            for (const auto& [a, amount] : byAddr) if (amount > most) { most = amount; best = a; }
            if (best.empty()) throw std::runtime_error("This wallet has no vault coins to vote with.");
            return best;
        };
        const QString voteKey = "thcNameVotes/" + (walletModel ? walletModel->getWalletName() : QString());
        auto load = [=, this]() {
            try {
                V->registry = registry();
                if (V->registry.empty()) { now->setText(tr("THC names are not available on this network yet.")); return; }
                const std::string pr = ccall("d778c911") + ccall("27378684") + ccall("641e90de");
                V->count = abiOutWord(ccall("da35c664"), 0);
                V->minProp = abiOutWord(ccall("48059c03"), 0);
                const uint64_t quorum = abiOutWord(ccall("1703a018"), 0);
                QString html = tr("<b>Prices per year now:</b> 3 letters %1 THC, 4 letters %2 THC, 5 or more %3 THC.")
                                   .arg(thc(abiOutWord(pr, 0)), thc(abiOutWord(pr, 1)), thc(abiOutWord(pr, 2)));
                V->open = UINT64_MAX;
                V->lastSettled = true;
                if (V->count > 0) {
                    V->last = V->count - 1;
                    const std::string p = ccall("013cf08b" + abiWord(V->last));
                    const int64_t end = abiOutWord(p, 3);
                    V->lastSettled = abiOutWord(p, 4) != 0;
                    V->lastEnd = end;
                    const bool passed = abiOutWord(p, 5) != 0;
                    const QString endDate = QDateTime::fromSecsSinceEpoch(end).toString("yyyy-MM-dd h:mm ap");
                    QString state = V->lastSettled ? (passed ? tr("passed") : tr("did not pass"))
                                    : QDateTime::currentSecsSinceEpoch() < end ? tr("Open until %1").arg(endDate)
                                                                               : tr("Ended %1, waiting to be counted").arg(endDate);
                    if (!V->lastSettled && QDateTime::currentSecsSinceEpoch() < end) V->open = V->last;
                    html += "<br>" + tr("<b>Vote %1:</b> 3 letters %2, 4 letters %3, 5 or more %4 THC. %5.<br>Yes %6 THC, No %7 THC "
                                        "(at least %8 THC must vote).")
                                         .arg(V->last + 1).arg(thc(abiOutWord(p, 0)), thc(abiOutWord(p, 1)), thc(abiOutWord(p, 2)), state,
                                                               thc(abiOutWord(p, 6)), thc(abiOutWord(p, 7)), thc(quorum));
                } else {
                    html += "<br>" + tr("No vote has been held yet. Proposing locks at least %1 THC as your yes vote.").arg(thc(V->minProp));
                }
                now->setText(html);
                yesBtn->setEnabled(V->open != UINT64_MAX);
                noBtn->setEnabled(V->open != UINT64_MAX);
                settleBtn->setEnabled(V->count > 0 && !V->lastSettled && QDateTime::currentSecsSinceEpoch() >= V->lastEnd);
                propBtn->setEnabled(V->lastSettled);
            } catch (...) {
                now->setText(rpcError(std::current_exception()));
            }
        };
        auto csend = [=, this](const QString& q, const std::string& data, const std::string& amount, const std::string& sender) {
            if (QMessageBox::question(vd, tr("Name price votes"), q) != QMessageBox::Yes) return false;
            WalletModel::UnlockContext ctx(walletModel->requestUnlock());
            if (!ctx.isValid()) return false;
            try {
                UniValue p(UniValue::VARR);
                p.push_back(V->registry);
                p.push_back(data);
                p.push_back(amount);
                p.push_back(300000);
                p.push_back(UniValue());
                p.push_back(sender);
                const UniValue r = rpc("sendtocontract", p);
                vst->setText(tr("<b style='color:%1'>Sent.</b> It shows after the next block. Transaction %2")
                                 .arg(C_G300, QString::fromStdString(r["txid"].get_str())));
                vfit();
                return true;
            } catch (...) {
                vst->setText(rpcError(std::current_exception()));
                return false;
            }
        };
        auto amountSats = [=]() -> std::string {
            bool ok = false;
            const double x = amt->text().trimmed().replace(",", "").toDouble(&ok);
            if (!ok || x <= 0) return "";
            return strprintf("%.8f", x);
        };
        auto remember = [=](uint64_t id, const std::string& vault) {
            QSettings().setValue(voteKey + "/" + QString::number(id), QString::fromStdString(vault));
        };
        auto doVote = [=, this](bool yes) {
            const std::string a = amountSats();
            if (a.empty()) { vst->setText(tr("Enter how much THC to lock.")); return; }
            try {
                const std::string voter = voterVault();
                if (csend(tr("Lock %1 THC voting %2 on vote %3?\n\nIt does not stake while locked. Take it back here after the vote ends.\nIt comes from your vault %4.")
                              .arg(QString::fromStdString(a), yes ? tr("YES") : tr("NO")).arg(V->open + 1).arg(QString::fromStdString(voter)),
                          "c9d27afe" + abiWord(V->open) + abiWord(yes ? 1 : 0), a, voter))
                    remember(V->open, voter);
            } catch (...) { vst->setText(rpcError(std::current_exception())); }
        };
        connect(yesBtn, &QPushButton::clicked, vd, [=] { doVote(true); });
        connect(noBtn, &QPushButton::clicked, vd, [=] { doVote(false); });
        connect(settleBtn, &QPushButton::clicked, vd, [=, this] {
            try {
                csend(tr("Count vote %1? Anyone may do this after it ends; it costs only the small fee.").arg(V->last + 1),
                      "fe0d94c1" + abiWord(V->last), "0", voterVault());
            } catch (...) { vst->setText(rpcError(std::current_exception())); }
        });
        connect(propBtn, &QPushButton::clicked, vd, [=, this] {
            bool o3, o4, o5;
            const double a3 = p3e->text().toDouble(&o3), a4 = p4e->text().toDouble(&o4), a5 = p5e->text().toDouble(&o5);
            if (!o3 || !o4 || !o5 || a3 <= 0 || a4 <= 0 || a5 <= 0) { vst->setText(tr("Enter all three yearly prices in THC.")); return; }
            std::string a = amountSats();
            if (a.empty()) a = strprintf("%.8f", V->minProp / 1e8);
            try {
                const std::string voter = voterVault();
                auto sats = [](double x) { return (uint64_t)std::llround(x * 1e8); };
                if (csend(tr("Propose new yearly prices: 3 letters %1, 4 letters %2, 5 or more %3 THC?\n\nThis locks %4 THC from your vault %5 as your yes vote for 30 days.")
                              .arg(a3).arg(a4).arg(a5).arg(QString::fromStdString(a), QString::fromStdString(voter)),
                          "40376d56" + abiWord(sats(a3)) + abiWord(sats(a4)) + abiWord(sats(a5)), a, voter))
                    remember(V->count, voter);
            } catch (...) { vst->setText(rpcError(std::current_exception())); }
        });
        connect(backBtn, &QPushButton::clicked, vd, [=, this] {
            // Every past vote this wallet locked THC in and has not taken back yet.
            int sent = 0;
            QStringList none;
            for (uint64_t id = 0; id < V->count; ++id) {
                const std::string vault = QSettings().value(voteKey + "/" + QString::number(id)).toString().toStdString();
                if (vault.empty()) continue;
                try {
                    UniValue p(UniValue::VARR);
                    p.push_back(vault);
                    const std::string id20 = rpc("getaddressinfo", p)["scriptPubKey"].get_str().substr(4, 40);
                    const uint64_t locked = abiOutWord(ccall("b0a41b3e" + abiWord(id) + std::string(24, '0') + id20), 0);
                    if (locked == 0) continue;
                    const std::string p2 = ccall("013cf08b" + abiWord(id));
                    if (QDateTime::currentSecsSinceEpoch() < (int64_t)abiOutWord(p2, 3)) { none << tr("vote %1 is still open").arg(id + 1); continue; }
                    UniValue lp(UniValue::VARR);
                    lp.push_back(1); lp.push_back(9999999);
                    UniValue ad(UniValue::VARR); ad.push_back(vault); lp.push_back(ad);
                    if (rpc("listunspent", lp).size() == 0) {
                        none << tr("send 1 THC to %1 first (it pays the fee to take back %2 THC)").arg(QString::fromStdString(vault), thc(locked));
                        continue;
                    }
                    if (csend(tr("Take back %1 THC from vote %2 into your vault %3?").arg(thc(locked)).arg(id + 1).arg(QString::fromStdString(vault)),
                              "2e1a7d4d" + abiWord(id), "0", vault)) ++sent;
                } catch (...) { none << rpcError(std::current_exception()); }
            }
            if (!sent && none.isEmpty()) vst->setText(tr("Nothing to take back."));
            else if (!none.isEmpty()) vst->setText(none.join("<br>"));
        });
        load();
        vd->show();
        vfit();
    });

    showMine();
    d->show();
    fit();
}

static QString RescueWait(int blocks)
{
    const int hours = (int)((blocks * 32LL + 3599) / 3600);
    if (hours >= 48) return QObject::tr("about %1 days").arg((hours + 23) / 24);
    return QObject::tr("about %1 hours").arg(std::max(1, hours));
}

void ThcToolsPage::checkRescueReady()
{
    if (!walletModel || rescueAsked) return;
    const QStringList pending = QSettings().value(namesKey("thcRescue", walletModel)).toStringList();
    if (pending.isEmpty()) return;
    int height = 0;
    try { height = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>(); } catch (...) { return; }
    int ready = 0;
    for (const QString& e : pending) if (e.section('|', 4, 4).toInt() <= height) ++ready;
    if (ready == 0) return;
    rescueAsked = true;
    if (QMessageBox::question(this, tr("Rescue old coins"),
            tr("Step 2 of your old coin rescue is ready for %1 old address(es). Move them into their vaults now?").arg(ready))
        == QMessageBox::Yes) rescueFrozenCoins();
}

void ThcToolsPage::rescueFrozenCoins()
{
    if (!walletModel) return;
    const QString key = namesKey("thcRescue", walletModel);
    QStringList pending = QSettings().value(key).toStringList();   // old|vault|commit txid|amount|step 2 from height
    int height = 0;
    try { height = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>(); } catch (...) {}

    if (!pending.isEmpty()) {
        int ready = 0, longest = 0;
        for (const QString& e : pending) {
            const int from = e.section('|', 4, 4).toInt();
            if (from <= height) ++ready; else longest = std::max(longest, from - height);
        }
        if (ready == 0) {
            QMessageBox::information(this, tr("Rescue old coins"),
                tr("Step 1 is done. Step 2 opens in %1 (block %2). Leave the wallet open or come back then; it will ask you when it is ready.")
                    .arg(RescueWait(longest)).arg(height + longest));
            return;
        }
        if (QMessageBox::question(this, tr("Rescue old coins"),
                tr("Step 2: move the coins of %1 old address(es) into their vault addresses now?").arg(ready)) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        QStringList left, errors;
        int done = 0;
        for (const QString& e : pending) {
            if (e.section('|', 4, 4).toInt() > height) { left << e; continue; }
            UniValue p(UniValue::VARR);
            p.push_back(e.section('|', 1, 1).toStdString());
            p.push_back(e.section('|', 2, 2).toStdString());
            p.push_back(e.section('|', 3, 3).toStdString());
            p.push_back(e.section('|', 0, 0).toStdString());
            try {
                rpc("rescuelegacycoins", p);
                ++done;
            } catch (...) {
                left << e;
                errors << e.section('|', 0, 0) + ": " + rpcError(std::current_exception());
            }
        }
        QSettings().setValue(key, left);
        QString msg = tr("Done. %1 old address(es) are moving into their own vault addresses and will show after the next block.").arg(done);
        if (!errors.isEmpty()) msg += tr("\n\nNot moved yet (press the button again later):\n%1").arg(errors.join("\n"));
        QMessageBox::information(this, tr("Rescue old coins"), msg);
        if (done > 0) showBackupPrompt();
        refresh();
        return;
    }

    // Step 1: one commitment per old address, each into its own new vault address (one to one, nothing combined).
    WalletModel::UnlockContext ctx(walletModel->requestUnlock());
    if (!ctx.isValid()) return;
    try {
        UniValue lp(UniValue::VARR);
        lp.push_back(1);
        const UniValue u = rpc("listunspent", lp);
        std::map<std::string, CAmount> old;
        CAmount total = 0;
        for (size_t i = 0; i < u.size(); ++i) {
            const UniValue& c = u[i];
            const std::string a = c["address"].isStr() ? c["address"].get_str() : std::string();
            if (a.empty() || IsVaultAddress(a)) continue;
            const CAmount v = AmountFromValue(c["amount"]);
            old[a] += v;
            total += v;
        }
        if (old.empty()) {
            QMessageBox::information(this, tr("Rescue old coins"), tr("This wallet has no frozen old style coins. Everything is already in your vault."));
            return;
        }
        if (QMessageBox::question(this, tr("Rescue old coins"),
                tr("Old style coins froze to protect them from quantum computers. Yours can still move into your vault in two steps:\n\n"
                   "Step 1 (now): the wallet publishes a sealed claim for each old address. It hides your old key, so nobody else can take the coins.\n"
                   "Step 2 (about a day later): the coins move into their own vault addresses.\n\n"
                   "%1 THC from %2 old address(es). Step 1 needs a few THC already in your vault to pay its small fee. Start step 1?")
                    .arg(fmtThc(total / 1e8, 8)).arg((int)old.size())) != QMessageBox::Yes) return;
        QStringList errors;
        bool need_funds = false;
        int started = 0, from_max = 0;
        for (const auto& [a, v] : old) {
            try {
                UniValue lab(UniValue::VARR);
                lab.push_back(ClaimLabel(a));
                const std::string vaddr = rpc("getnewvaultaddress", lab).get_str();
                UniValue p(UniValue::VARR);
                p.push_back(vaddr);
                p.push_back(UniValue());
                p.push_back(UniValue());
                p.push_back(a);
                const UniValue r = rpc("rescuelegacycoins", p);
                const int from = r["reveal_from_height"].getInt<int>();
                pending << QString::fromStdString(a + "|" + vaddr + "|" + r["txid"].get_str() + "|" + r["amount"].getValStr()) + "|" + QString::number(from);
                from_max = std::max(from_max, from);
                ++started;
            } catch (...) {
                const QString e = rpcError(std::current_exception());
                if (e.contains("needs a few THC")) { need_funds = true; break; }
                errors << QString::fromStdString(a) + ": " + e;
            }
        }
        QSettings().setValue(key, pending);
        QString msg;
        if (started > 0) {
            msg = tr("Step 1 is sent for %1 old address(es). Step 2 opens in %2 (block %3). The wallet will ask you when it is ready.")
                      .arg(started).arg(RescueWait(std::max(0, from_max - height))).arg(from_max);
        }
        if (need_funds) {
            std::string addr;
            try { addr = rpc("getnewvaultaddress", UniValue(UniValue::VARR)).get_str(); } catch (...) {}
            msg += (msg.isEmpty() ? QString() : QString("\n\n")) +
                   tr("Step 1 needs a few THC (about 2) in your vault to pay its fee. Have someone send a little THC to your vault address:\n\n%1\n\nThen press the button again.")
                       .arg(QString::fromStdString(addr));
        }
        if (!errors.isEmpty()) msg += tr("\n\nNot started:\n%1").arg(errors.join("\n"));
        QMessageBox::information(this, tr("Rescue old coins"), msg);
    } catch (...) {
        QMessageBox::warning(this, tr("Rescue old coins"), tr("The rescue did not go through: %1").arg(rpcError(std::current_exception())));
    }
    refresh();
}

void ThcToolsPage::autoRenewNames()
{
    if (!walletModel) return;
    const QStringList names = QSettings().value(namesKey("thcNamesAuto", walletModel)).toStringList();
    if (names.isEmpty()) return;
    const int64_t now = QDateTime::currentSecsSinceEpoch();
    // Names run out by chain time (the contract uses the block time), so measure "days left" the same way.
    int64_t chainNow = now;
    try { chainNow = rpc("getblockchaininfo", UniValue(UniValue::VARR), false)["mediantime"].getInt<int64_t>(); } catch (...) {}
    struct Due { std::string key, registry, price; int days; };
    std::vector<Due> due;
    for (const QString& n : names) {
        try {
            // Not again within a day (the renewal may still be waiting for a block).
            const QString lastKey = namesKey("thcNamesRenewed", walletModel) + "/" + n;
            if (now - QSettings().value(lastKey, 0).toLongLong() < 86400) continue;
            UniValue p(UniValue::VARR);
            p.push_back(n.toStdString() + ".thc");
            const UniValue r = rpc("resolvename", p, false);
            const std::string status = r["status"].get_str();
            if (status != "registered" && status != "expired") continue;   // gone past the grace period, or not active yet
            UniValue idp(UniValue::VARR);
            idp.push_back(r["owner"].get_str());
            if (rpc("findvaultbyid", idp).get_str().empty()) continue;   // given away: no longer ours to renew
            const int64_t left = r["expires"].getInt<int64_t>() - chainNow;
            if (left > 60 * 86400) continue;
            UniValue cp(UniValue::VARR);
            cp.push_back(r["registry"].get_str());
            cp.push_back("19b989a0" + abiWord(0x40) + abiWord(1) + abiStr(n.toStdString()));
            const UniValue c = rpc("callcontract", cp, false);
            if (c["executionResult"]["excepted"].get_str() != "None") continue;
            const uint64_t sats = abiOutWord(c["executionResult"]["output"].get_str(), 0);
            due.push_back({n.toStdString(), r["registry"].get_str(), strprintf("%d.%08d", sats / 100000000, sats % 100000000),
                           int(left / 86400)});
        } catch (...) {}
    }
    if (due.empty()) return;
    QStringList what;
    for (const Due& x : due)
        what << (x.days >= 0 ? tr("%1.thc (%2 days left): %3 THC").arg(QString::fromStdString(x.key)).arg(x.days).arg(QString::fromStdString(x.price))
                             : tr("%1.thc (ran out %2 days ago, still yours to renew): %3 THC").arg(QString::fromStdString(x.key)).arg(-x.days).arg(QString::fromStdString(x.price)));
    // Unlocked: renew right away. Locked: ask once for the password.
    if (walletModel->getEncryptionStatus() == WalletModel::Locked) {
        if (autoRenewDeclined) return;   // asked once this session already
        if (QMessageBox::question(this, tr("Renew THC names"),
                tr("Auto renew is on for these names, and they are running out:\n\n%1\n\nEnter your password to renew each for 1 year now?")
                    .arg(what.join("\n")), QMessageBox::Yes | QMessageBox::No, QMessageBox::Yes) != QMessageBox::Yes) {
            autoRenewDeclined = true;
            return;
        }
    }
    WalletModel::UnlockContext ctx(walletModel->requestUnlock());
    if (!ctx.isValid()) return;
    QStringList done, failed;
    for (const Due& x : due) {
        try {
            UniValue p(UniValue::VARR);
            p.push_back(x.registry);
            p.push_back("acf1a841" + abiWord(0x40) + abiWord(1) + abiStr(x.key));
            p.push_back(x.price);
            p.push_back(300000);
            rpc("sendtocontract", p);
            QSettings().setValue(namesKey("thcNamesRenewed", walletModel) + "/" + QString::fromStdString(x.key), (qlonglong)now);
            done << QString::fromStdString(x.key) + ".thc";
        } catch (...) {
            failed << tr("%1.thc: %2").arg(QString::fromStdString(x.key), rpcError(std::current_exception()));
        }
    }
    QString msg;
    if (!done.isEmpty()) msg += tr("Renewed for 1 more year: %1. It shows after the next block.").arg(done.join(", "));
    if (!failed.isEmpty()) msg += (msg.isEmpty() ? "" : "\n\n") + tr("Could not renew:\n%1").arg(failed.join("\n"));
    QMessageBox::information(this, tr("Renew THC names"), msg);
}

void ThcToolsPage::hashVault()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Maximum safety vault"), &v);
    v->addWidget(wrapLabel(tr(
        "<p><b>A hash vault is the most conservative place for coins you are keeping.</b> Its signatures (SLH-DSA, NIST FIPS 205) "
        "rest on SHA-256 alone, with no lattice math at all. Your normal vault (ML-DSA) is already post quantum; this is a second, "
        "different kind of protection.</p>"
        "<p><b>Covered by your backup:</b> the keys come from the same master seed as your 24 words and your wallet backup.</p>"
        "<p><b>Trade offs:</b> hash vault coins <b>do not stake</b>, and moving one out costs about twice a normal vault coin. "
        "Normal sends never use them; they move only from here or when you pick them in Coin Control.</p>")));
    auto* bal = wrapLabel("", "dlgBig");
    v->addWidget(bal);
    auto* amt = new QLineEdit;
    amt->setPlaceholderText(tr("Amount of THC to move into the hash vault"));
    v->addWidget(amt);
    auto* inBtn = new QPushButton(tr("Move Into Hash Vault"));
    auto* outBtn = new QPushButton(tr("Move All Back To My Vault"));
    outBtn->setObjectName("ghost");
    auto* row = new QHBoxLayout;
    row->addWidget(inBtn);
    row->addWidget(outBtn);
    row->addStretch();
    v->addLayout(row);
    auto* st = wrapLabel("");
    v->addWidget(st);
    // Hash vault coins of this wallet: scriptPubKey OP_3 <32 bytes> (hex 5320...).
    auto hashCoins = [this]() {
        UniValue p(UniValue::VARR);
        p.push_back(0);
        const UniValue u = rpc("listunspent", p);
        std::vector<UniValue> out;
        for (size_t i = 0; i < u.size(); ++i) {
            if (u[i]["scriptPubKey"].get_str().rfind("5320", 0) == 0) out.push_back(u[i]);
        }
        return out;
    };
    auto update = [=]() {
        try {
            double total = 0;
            int n = 0;
            for (const UniValue& c : hashCoins()) { total += c["amount"].get_real(); ++n; }
            bal->setText(tr("%1 THC in hash vaults").arg(fmtThc(total, 8)));
            outBtn->setEnabled(n > 0);
        } catch (...) {
            bal->setText(rpcError(std::current_exception()));
        }
    };
    update();
    connect(inBtn, &QPushButton::clicked, d, [=, this] {
        bool ok = false;
        const double a = amt->text().trimmed().replace(",", "").toDouble(&ok);
        if (!ok || a <= 0) { st->setText(tr("Enter an amount.")); return; }
        if (QMessageBox::question(d, tr("Maximum safety vault"),
                tr("Move %1 THC into a hash vault?\n\nThese coins will stop staking. Moving them out later costs about twice a normal vault coin.")
                    .arg(fmtThc(a, 8))) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            UniValue lab(UniValue::VARR);
            lab.push_back("maximum safety");
            const std::string addr = rpc("getnewhashvaultaddress", lab).get_str();
            UniValue p(UniValue::VARR);
            p.push_back(addr);
            p.push_back(UniValue(a));
            const UniValue r = rpc("sendtoaddress", p);
            st->setText(tr("<b style='color:%1'>Sent to your hash vault.</b> It shows after the next block. Transaction %2")
                            .arg(C_G300, QString::fromStdString(r.get_str())));
            amt->clear();
            update();
            refresh();
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
        }
    });
    connect(outBtn, &QPushButton::clicked, d, [=, this] {
        if (QMessageBox::question(d, tr("Maximum safety vault"),
                tr("Move every hash vault coin back into your normal vault, where it can stake again?")) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            UniValue ins(UniValue::VARR);
            for (const UniValue& c : hashCoins()) {
                if (c["confirmations"].getInt<int>() < 1) continue;
                UniValue in(UniValue::VOBJ);
                in.pushKV("txid", c["txid"].get_str());
                in.pushKV("vout", c["vout"].getInt<int>());
                ins.push_back(in);
            }
            if (ins.empty()) { st->setText(tr("Hash vault coins can move back after one confirmation.")); return; }
            UniValue lab(UniValue::VARR);
            lab.push_back("vault");
            const std::string dest = rpc("getnewvaultaddress", lab).get_str();
            UniValue rcp(UniValue::VARR);
            rcp.push_back(dest);
            UniValue opt(UniValue::VOBJ);
            opt.pushKV("inputs", ins);
            UniValue p(UniValue::VARR);
            p.push_back(rcp);
            p.push_back(UniValue());          // conf_target
            p.push_back(UniValue());          // estimate_mode
            p.push_back(UniValue());          // fee_rate
            p.push_back(opt);
            rpc("sendall", p);
            st->setText(tr("<b style='color:%1'>Moving back to your vault.</b> It shows after the next block and can stake once it is 500 blocks old.")
                            .arg(C_G300));
            update();
            refreshStakingKeys();
            refresh();
        } catch (...) {
            st->setText(rpcError(std::current_exception()));
        }
    });
    d->resize(640, 520);
    d->show();
}

void ThcToolsPage::vaultHelp()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("What is a vault?"), &v);
    const QString z = IsTestnet() ? "tthc1z" : "thc1z";
    const QString t = IsTestnet() ? "t" : "T";
    v->addWidget(wrapLabel(tr(
        "<p><b>A vault is a HempCoin address that a quantum computer cannot break.</b> Coins in a vault can only move with a "
        "post quantum signature (NIST FIPS 204), checked by every node.</p>"
        "<p><b>How to tell:</b> vault addresses start with <b>%1</b>. Old style addresses start with <b>%2</b>. The IN YOUR VAULT card shows "
        "how much is protected and how much is not.</p>"
        "<p><b>Getting coins into your vault:</b> press <b>Move Into My Vault</b>. Coins carried over from the old chain can only move into "
        "a vault, so this also claims them. Anything sent to your Receive address goes straight into a vault.</p>"
        "<p><b>Staking:</b> vault coins stake. Press <b>Start Staking</b> and keep the wallet open. A coin can stake once it is "
        "500 blocks old (about 4.5 hours) and rests again after it wins. Each win pays at least 0.9 THC, plus the chance of a "
        "lucky, wildcard or mega block.</p>"
        "<p><b>Backups:</b> your vault keys come from this wallet, so one wallet backup saves them all. You can also write the vault "
        "key down as 24 words in Quantum Vault, Claim Old Coins.</p>"
        "<p><b>Why bother:</b> old style coins freeze the block after the public quantum canary is ever spent, or at the backstop "
        "about ten years from launch. Vault coins never freeze.</p>").arg(z, t)));
    d->resize(640, 560);
    v->addWidget(wrapLabel(tr("<b>Stay safe</b><br>"
        "Keep your old wallet.dat until your coins show in your vault and your new wallet is backed up.<br>"
        "Nobody from HempCoin will ever ask for your wallet file, keys or 24 words.<br>"
        "Only download the wallet from hempcoin.org."), "dlgWarn"));
    d->show();
}

void ThcToolsPage::openUrl(const QString& url)
{
    QDesktopServices::openUrl(QUrl(url));
}

void ThcToolsPage::importOldKeys()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Bring In Old Coins"), &v);
    v->addWidget(wrapLabel(tr("Bring coins in from your Komodo era THC wallet. Your coins move straight into a new vault in this wallet, "
                              "protected by post quantum keys. The old keys are only used for the move and are never stored here. "
                              "Your old file is only read, never changed.")));
    v->addWidget(wrapLabel(tr("Only paste or open your keys here, inside your own wallet. Never paste them into a website, chat or email. "
                              "Nobody from HempCoin will ever ask for them."), "dlgWarn"));
    // Open My Old Wallet
    auto* fileRow = new QHBoxLayout;
    auto* openBtn = new QPushButton(tr("Open My Old Wallet..."));
    openBtn->setObjectName("thcAction");
    auto* pass = new QLineEdit;
    pass->setEchoMode(QLineEdit::Password);
    pass->setPlaceholderText(tr("Old wallet password, if it had one"));
    fileRow->addWidget(openBtn);
    fileRow->addWidget(pass, 1);
    v->addLayout(fileRow);
    // Or paste keys
    v->addWidget(wrapLabel(tr("Or paste one private key or a list (paper wallet or exported keys), one per line:")));
    auto* keys = new QPlainTextEdit;
    keys->setPlaceholderText("Uw1...\nUx2...");
    keys->setMinimumHeight(120);
    v->addWidget(keys);
    auto* status = wrapLabel("");
    v->addWidget(status);
    auto* row = new QHBoxLayout;
    auto* go = new QPushButton(tr("Move My Coins"));
    go->setObjectName("thcAction");
    row->addStretch();
    row->addWidget(go);
    v->addLayout(row);
    connect(openBtn, &QPushButton::clicked, d, [=, this] {
        // Start where a 2014 HempCoin wallet lives if one is there (the new mainnet keeps its own files in a subfolder).
        QString start = QDir::homePath();
        const fs::path old_dir = GetDefaultDataDir();
        if (fs::exists(old_dir / "wallet.dat")) start = GUIUtil::PathToQString(old_dir);
        const QString path = QFileDialog::getOpenFileName(d, tr("Open your old wallet.dat"), start, tr("Wallet files (*.dat);;All files (*)"));
        if (path.isEmpty()) return;
        status->setText(tr("Reading your old wallet..."));
        QApplication::processEvents();
        try {
            UniValue p(UniValue::VARR);
            p.push_back(path.toStdString());
            p.push_back(pass->text().toStdString());
            const UniValue r = rpc("readoldwallet", p);
            pass->clear();
            QStringList found;
            for (size_t i = 0; i < r["keys"].size(); ++i) found << QString::fromStdString(r["keys"][i].get_str());
            status->setText(tr("Found %1 keys in the old wallet.").arg(found.size()));
            sweepKeys(found, status);
        } catch (...) {
            status->setText(tr("<b style='color:#e88080'>%1</b>").arg(rpcError(std::current_exception())));
        }
    });
    connect(go, &QPushButton::clicked, d, [=, this] {
        const QStringList parts = keys->toPlainText().split(QRegularExpression("[\\s,;]+"), Qt::SkipEmptyParts);
        keys->clear();
        QApplication::clipboard()->clear();
        if (parts.isEmpty()) { status->setText(tr("Paste at least one key.")); return; }
        sweepKeys(parts, status);
    });
    d->show();
}

void ThcToolsPage::sweepKeys(const QStringList& wifs, QLabel* status)
{
    if (!walletModel) return;
    WalletModel::UnlockContext ctx(walletModel->requestUnlock());
    if (!ctx.isValid()) return;
    // 1. Turn keys into addresses, dropping anything that is not a key. Keys never leave this process.
    std::map<std::string, std::string> wif_for_script;
    std::vector<std::string> descs;
    int bad = 0;
    for (const QString& w : wifs) {
        CKey k = DecodeSecret(w.trimmed().toStdString());
        if (!k.IsValid()) { ++bad; continue; }
        const CPubKey pub = k.GetPubKey();
        const std::string spk = HexStr(GetScriptForDestination(PKHash(pub)));
        if (wif_for_script.emplace(spk, EncodeSecret(k)).second) descs.push_back("pkh(" + HexStr(pub) + ")");
    }
    if (descs.empty()) {
        status->setText(bad ? tr("That doesn't look like a HempCoin key.") : tr("No keys found."));
        return;
    }
    // 2. Find which keys hold coins. Scans the coin list in groups so a million keys still fit in memory.
    QProgressDialog progress(tr("Checking your keys"), QString(), 0, (int)descs.size(), this);
    progress.setWindowModality(Qt::WindowModal);
    progress.setMinimumDuration(0);
    struct Found { std::string txid; int vout; std::string spk; CAmount amount; };
    std::vector<Found> coins;
    CAmount total = 0;
    const size_t group = 20000;
    try {
        for (size_t at = 0; at < descs.size(); at += group) {
            progress.setValue((int)at);
            progress.setLabelText(tr("Checked %1 of %2 keys, found %3 with coins").arg(at).arg(descs.size()).arg(coins.size()));
            QCoreApplication::processEvents();
            UniValue list(UniValue::VARR);
            for (size_t i = at; i < std::min(descs.size(), at + group); ++i) list.push_back(descs[i]);
            UniValue p(UniValue::VARR);
            p.push_back("start");
            p.push_back(list);
            const UniValue r = rpc("scantxoutset", p, false);
            const UniValue& u = r["unspents"];
            for (size_t i = 0; i < u.size(); ++i) {
                Found f{u[i]["txid"].get_str(), u[i]["vout"].getInt<int>(), u[i]["scriptPubKey"].get_str(), AmountFromValue(u[i]["amount"])};
                total += f.amount;
                coins.push_back(f);
            }
        }
    } catch (...) {
        progress.setValue((int)descs.size());
        status->setText(tr("Checking the keys failed: %1").arg(rpcError(std::current_exception())));
        return;
    }
    progress.setValue((int)descs.size());
    if (coins.empty()) {
        status->setText(tr("Checked %1 keys. None of them has coins on the new chain.").arg(descs.size()));
        return;
    }
    // One to one (Tim, Dec 16): every old address keeps its own balance on its own new vault address. Nothing is
    // merged across old addresses, so the ledger keeps the address spread of the old chain.
    std::map<std::string, std::vector<size_t>> by_addr;      // old address script -> its coins
    std::vector<std::string> addr_order;
    for (size_t i = 0; i < coins.size(); ++i) {
        if (by_addr.find(coins[i].spk) == by_addr.end()) addr_order.push_back(coins[i].spk);
        by_addr[coins[i].spk].push_back(i);
    }
    if (QMessageBox::question(this, tr("Move your coins"),
            tr("Found %1 THC on %2 coins at %3 old addresses.\n\nMove each old address into its own new vault address in this wallet? "
               "Every address keeps its own balance; nothing is combined. Big balances arrive as staking pieces of about 10,000 THC "
               "at that same address, so after a win only one piece rests. A small network fee applies to each address.")
                .arg(fmtThc(total / 1e8, 8)).arg(coins.size()).arg(addr_order.size())) != QMessageBox::Yes) {
        status->setText(tr("Found %1 THC. Nothing was moved.").arg(fmtThc(total / 1e8, 8)));
        return;
    }
    // 3. Plan transactions under the size limit. Each old address pays its own fee share out of its own coins
    //    (ClaimFee: 180 bytes per old coin, uncompressed keys, plus 50 per vault piece) and is paid in staking pieces
    //    at its own vault address. An address too small to pay its share stays where it is (never merged).
    std::vector<std::pair<std::string, std::vector<size_t>>> groups;
    std::vector<CAmount> amounts;
    for (const Found& f : coins) amounts.push_back(f.amount);
    for (const std::string& spk : addr_order) groups.emplace_back(spk, by_addr[spk]);
    const auto plan = PlanClaimParts(groups, amounts);
    std::map<std::string, std::string> vault_for;               // old address script -> its own new vault address
    const int parts = (int)plan.size();
    QProgressDialog prog2(tr("Moving your coins into your vault"), QString(), 0, parts, this);
    prog2.setWindowModality(Qt::WindowModal);
    prog2.setMinimumDuration(0);
    int sent = 0, left = 0;
    CAmount moved = 0;
    QString err;
    for (int n = 0; n < parts && err.isEmpty(); ++n) {
        prog2.setValue(n);
        prog2.setLabelText(tr("Moving your coins into your vault\nPart %1 of %2").arg(n + 1).arg(parts));
        QCoreApplication::processEvents();
        std::vector<std::pair<std::string, int>> ins;
        std::vector<std::pair<std::string, CAmount>> outs;
        UniValue prev(UniValue::VARR), keyset(UniValue::VARR);
        std::set<std::string> used;
        CAmount part_moved = 0;
        try {
            for (const ClaimSlice& sl : plan[n]) {
                const CAmount fee = ClaimFee(sl.idx.size(), ClaimPieces(sl.sum), outs.empty());
                if (sl.sum <= fee + 1000) { ++left; continue; }      // too small to move on its own: stays put
                std::string& vaddr = vault_for[sl.key];
                if (vaddr.empty()) {
                    UniValue lab(UniValue::VARR);
                    lab.push_back(ClaimLabel(sl.key));
                    vaddr = rpc("getnewvaultaddress", lab).get_str();
                }
                for (size_t i : sl.idx) {
                    const Found& f = coins[i];
                    ins.emplace_back(f.txid, f.vout);
                    UniValue pv(UniValue::VOBJ);
                    pv.pushKV("txid", f.txid); pv.pushKV("vout", f.vout); pv.pushKV("scriptPubKey", f.spk); pv.pushKV("amount", ValueFromAmount(f.amount));
                    prev.push_back(pv);
                }
                if (used.insert(sl.key).second) keyset.push_back(wif_for_script[sl.key]);
                AddPieces(outs, vaddr, sl.sum - fee, sl.sum);
                part_moved += sl.sum - fee;
            }
            if (outs.empty()) continue;
            const std::string raw = BuildClaimTx(ins, outs);
            UniValue sp(UniValue::VARR);
            sp.push_back(raw); sp.push_back(keyset); sp.push_back(prev);
            const UniValue signedtx = rpc("signrawtransactionwithkey", sp, false);
            if (!signedtx["complete"].get_bool()) throw std::runtime_error("a key could not sign its coin");
            UniValue snd(UniValue::VARR);
            snd.push_back(signedtx["hex"].get_str());
            rpc("sendrawtransaction", snd, false);
            ++sent;
            moved += part_moved;
        } catch (...) {
            err = rpcError(std::current_exception());
        }
    }
    prog2.setValue(parts);
    wif_for_script.clear();
    if (sent == 0) {
        status->setText(tr("<b style='color:#e88080'>The move did not go through: %1</b>").arg(err));
        return;
    }
    QString msg = tr("<b style='color:%1'>Moved %2 THC into your vault</b>: %3 old addresses, each to its own vault address, in %4 transaction(s). It shows after the next block.")
                      .arg(C_G300, fmtThc(moved / 1e8, 8)).arg((int)vault_for.size()).arg(sent);
    if (left > 0) msg += tr("<br>%1 old address(es) hold less than their own network fee and were left where they are.").arg(left);
    if (!err.isEmpty()) msg += tr("<br>Some coins did not move yet (%1). Wait one block and run it again to move the rest.").arg(err);
    status->setText(msg);
    refreshStakingKeys();
    showBackupPrompt(true);
    refresh();
}

void ThcToolsPage::quantumVault()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Quantum Vault"), &v);
    v->addWidget(wrapLabel(tr("A vault address starts with thc1z (NIST FIPS 204) or thc1r (hash vault, NIST FIPS 205). "
                              "Coins in it can only move with a post quantum signature, enforced by every node since block 0. "
                              "Vault coins can stake. The seed is the only key: anyone with it can spend the vault, and losing it loses the coins.")));
    auto* tabs = new QTabWidget;
    v->addWidget(tabs);

    // Create
    auto* create = new QWidget;
    auto* cv = new QVBoxLayout(create);
    auto* hashType = new QCheckBox(tr("Hash vault (thc1r, FIPS 205): rests on SHA-256 only, larger fees to spend"));
    cv->addWidget(hashType);
    auto* makeBtn = new QPushButton(tr("Create a New Vault"));
    cv->addWidget(makeBtn);
    auto* addr = wrapLabel("", "dlgMono");
    auto* seedWarn = wrapLabel(tr("Write this seed down on paper and keep it offline. Never share it."), "dlgWarn");
    auto* seed = wrapLabel("", "dlgMono");
    auto* saved = new QCheckBox(tr("I wrote my seed down on paper"));
    auto* amt = new QLineEdit;
    amt->setPlaceholderText(tr("Amount of THC to move into the vault"));
    auto* sendBtn = new QPushButton(tr("Move Coins Into Vault"));
    auto* copyAddr = new QPushButton(tr("Copy Address"));
    copyAddr->setObjectName("ghost");
    auto* copySeed = new QPushButton(tr("Copy Seed"));
    copySeed->setObjectName("ghost");
    auto* cstatus = wrapLabel("");
    for (QWidget* w : std::initializer_list<QWidget*>{addr, copyAddr, seedWarn, seed, copySeed, saved, amt, sendBtn}) { cv->addWidget(w); w->setVisible(false); }
    cv->addWidget(cstatus);
    cv->addStretch();
    sendBtn->setEnabled(false);
    connect(saved, &QCheckBox::toggled, sendBtn, &QPushButton::setEnabled);
    connect(copyAddr, &QPushButton::clicked, d, [addr] { QApplication::clipboard()->setText(addr->text()); });
    connect(copySeed, &QPushButton::clicked, d, [seed] { QApplication::clipboard()->setText(seed->text()); });
    connect(makeBtn, &QPushButton::clicked, d, [=, this] {
        try {
            UniValue r = rpc(hashType->isChecked() ? "createhashvault" : "createquantumvault", UniValue(UniValue::VARR), false);
            hashType->setVisible(false);
            addr->setText(QString::fromStdString(r["address"].get_str()));
            seed->setText(QString::fromStdString(r["seed"].get_str()));
            for (QWidget* w : std::initializer_list<QWidget*>{addr, copyAddr, seedWarn, seed, copySeed, saved, amt, sendBtn}) w->setVisible(true);
            makeBtn->setVisible(false);
        } catch (...) {
            cstatus->setText(rpcError(std::current_exception()));
        }
    });
    connect(sendBtn, &QPushButton::clicked, d, [=, this] {
        bool ok = false;
        double a = amt->text().trimmed().replace(",", "").toDouble(&ok);
        if (!ok || a <= 0) { cstatus->setText(tr("Enter an amount.")); return; }
        if (QMessageBox::question(d, tr("Move coins"), tr("Move %1 THC into the vault?").arg(fmtThc(a, 8))) != QMessageBox::Yes) return;
        UniValue p(UniValue::VARR);
        p.push_back(addr->text().toStdString());
        p.push_back(UniValue(a));
        try {
            UniValue r = rpc("sendtoaddress", p);
            cstatus->setText(tr("<b style='color:%1'>Sent.</b> Transaction %2").arg(C_G300, QString::fromStdString(r.get_str())));
            refresh();
        } catch (...) {
            cstatus->setText(rpcError(std::current_exception()));
        }
    });
    tabs->addTab(create, tr("Create"));

    // Check
    auto* check = new QWidget;
    auto* kv = new QVBoxLayout(check);
    auto* cseed = new QLineEdit;
    cseed->setEchoMode(QLineEdit::Password);
    cseed->setPlaceholderText(tr("Vault seed"));
    auto* checkBtn = new QPushButton(tr("Check Vault Balance"));
    auto* big = wrapLabel("", "dlgBig");
    auto* kstatus = wrapLabel("");
    kv->addWidget(cseed);
    kv->addWidget(checkBtn);
    kv->addWidget(big);
    kv->addWidget(kstatus);
    kv->addStretch();
    connect(checkBtn, &QPushButton::clicked, d, [=, this] {
        try {
            UniValue p(UniValue::VARR);
            p.push_back(cseed->text().trimmed().toStdString());
            UniValue r = rpc("createquantumvault", p, false);
            const std::string a = r["address"].get_str();
            const std::string ah = rpc("createhashvault", p, false)["address"].get_str();
            UniValue scan(UniValue::VARR);
            scan.push_back("start");
            UniValue descs(UniValue::VARR);
            descs.push_back("addr(" + a + ")");
            descs.push_back("addr(" + ah + ")");
            scan.push_back(descs);
            QApplication::setOverrideCursor(Qt::WaitCursor);
            UniValue s = rpc("scantxoutset", scan, false);
            QApplication::restoreOverrideCursor();
            big->setText(fmtThc(s["total_amount"].get_real(), 8) + " THC");
            kstatus->setText(tr("Vault %1").arg(QString::fromStdString(a)));
        } catch (...) {
            QApplication::restoreOverrideCursor();
            kstatus->setText(rpcError(std::current_exception()));
        }
    });
    tabs->addTab(check, tr("Check"));

    // Sweep
    auto* sweep = new QWidget;
    auto* sv = new QVBoxLayout(sweep);
    auto* sseed = new QLineEdit;
    sseed->setEchoMode(QLineEdit::Password);
    sseed->setPlaceholderText(tr("Vault seed"));
    auto* dest = new QLineEdit;
    dest->setPlaceholderText(tr("Send everything to this address"));
    auto* mine = new QPushButton(tr("Use an Address From My Wallet"));
    mine->setObjectName("ghost");
    auto* sweepBtn = new QPushButton(tr("Move Everything Out"));
    auto* sstatus = wrapLabel("");
    sv->addWidget(wrapLabel(tr("For a separate vault you made with its own seed. Coins in this wallet's vault are already your balance: "
                               "just use Send.")));
    sv->addWidget(sseed);
    sv->addWidget(dest);
    sv->addWidget(mine);
    sv->addWidget(sweepBtn);
    sv->addWidget(sstatus);
    sv->addStretch();
    connect(mine, &QPushButton::clicked, d, [=, this] {
        try {
            UniValue p(UniValue::VARR);
            p.push_back("Vault sweep");
            p.push_back("legacy");
            dest->setText(QString::fromStdString(rpc("getnewaddress", p).get_str()));
        } catch (...) {
            sstatus->setText(rpcError(std::current_exception()));
        }
    });
    connect(sweepBtn, &QPushButton::clicked, d, [=, this] {
        if (QMessageBox::question(d, tr("Sweep vault"), tr("Move every coin in this vault to %1?").arg(dest->text())) != QMessageBox::Yes) return;
        UniValue p(UniValue::VARR);
        p.push_back(sseed->text().trimmed().toStdString());
        p.push_back(dest->text().trimmed().toStdString());
        QApplication::setOverrideCursor(Qt::WaitCursor);
        try {
            UniValue r;
            try {
                r = rpc("sweepquantumvault", p, false);
            } catch (...) {
                r = rpc("sweephashvault", p, false); // the same seed may be a hash vault
            }
            QApplication::restoreOverrideCursor();
            sstatus->setText(tr("<b style='color:%1'>Sent %2 THC</b> (fee %3). Transaction %4")
                                 .arg(C_G300, QString::fromStdString(r["amount"].getValStr()), QString::fromStdString(r["fee"].getValStr()), QString::fromStdString(r["txid"].get_str())));
            refresh();
        } catch (...) {
            QApplication::restoreOverrideCursor();
            sstatus->setText(rpcError(std::current_exception()));
        }
    });
    tabs->addTab(sweep, tr("Empty a Vault by Seed"));

    // Stake from vault
    auto* stake = new QWidget;
    auto* stv = new QVBoxLayout(stake);
    stv->addWidget(wrapLabel(tr("Stake coins held in your vaults. Blocks are signed with the vault's post quantum key, "
                                "and rewards go back into the same vault. Keep this wallet open. Vault keys stay in memory only "
                                "and are wiped when you stop or close the wallet. Coins you claimed with Claim Old Coins are in "
                                "this wallet's vaults: press Stake My Wallet's Vaults. A coin can stake once it is 500 blocks old "
                                "(about 4.4 hours).")));
    auto* stMine = new QPushButton(tr("Stake My Wallet's Vaults"));
    stv->addWidget(stMine);
    stv->addWidget(wrapLabel(tr("Or stake a separate vault by its seed:")));
    auto* stseed = new QLineEdit;
    stseed->setEchoMode(QLineEdit::Password);
    stseed->setPlaceholderText(tr("Vault seed"));
    auto* stBig = wrapLabel("", "dlgBig");
    auto* stInfo = wrapLabel("");
    auto* strow = new QHBoxLayout;
    auto* stStart = new QPushButton(tr("Start Vault Staking"));
    auto* stStop = new QPushButton(tr("Stop"));
    stStop->setObjectName("ghost");
    strow->addWidget(stStop);
    strow->addStretch();
    strow->addWidget(stStart);
    stv->addWidget(stseed);
    stv->addLayout(strow);
    stv->addWidget(stBig);
    stv->addWidget(stInfo);
    stv->addStretch();
    auto showStake = [=, this] {
        try {
            UniValue st = rpc("getvaultstakinginfo", UniValue(UniValue::VARR), false);
            const bool running = st["running"].get_bool();
            stBig->setText(running ? tr("Vault staking is ON") : tr("Vault staking is OFF"));
            stInfo->setText(tr("Vaults: <b>%1</b> &nbsp; Coins: <b>%2</b> (%3 old enough to stake) &nbsp; Weight: <b>%4 THC</b><br>Blocks staked: <b>%5</b> %6")
                                .arg(st["vaults"].getInt<int>()).arg(st["coins"].getInt<int>()).arg(st["mature_coins"].getInt<int>())
                                .arg(QString::fromStdString(st["weight"].getValStr())).arg(st["blocks_staked"].getInt<int>())
                                .arg(st["last_error"].get_str().empty() ? QString() : tr("<br>Last problem: %1").arg(QString::fromStdString(st["last_error"].get_str()))));
        } catch (...) {
            stInfo->setText(rpcError(std::current_exception()));
        }
    };
    showStake();
    auto* stTimer = new QTimer(d);
    connect(stTimer, &QTimer::timeout, d, showStake);
    stTimer->start(5000);
    connect(stStart, &QPushButton::clicked, d, [=, this] {
        UniValue seeds(UniValue::VARR);
        seeds.push_back(stseed->text().trimmed().toStdString());
        UniValue p(UniValue::VARR);
        p.push_back(seeds);
        try {
            rpc("startvaultstaking", p, false);
            stseed->clear();
            showStake();
        } catch (...) {
            stInfo->setText(rpcError(std::current_exception()));
        }
    });
    connect(stMine, &QPushButton::clicked, d, [=, this] {
        try {
            UniValue seeds = rpc("getvaultstakingseeds", UniValue(UniValue::VARR));
            if (seeds.empty()) { stInfo->setText(tr("No coins in this wallet's vaults yet. Claim or receive coins first.")); return; }
            UniValue p(UniValue::VARR);
            p.push_back(seeds);
            rpc("startvaultstaking", p, false);
            showStake();
        } catch (...) {
            stInfo->setText(rpcError(std::current_exception()));
        }
    });
    connect(stStop, &QPushButton::clicked, d, [=, this] {
        try { rpc("stopvaultstaking", UniValue(UniValue::VARR), false); } catch (...) {}
        showStake();
    });
    tabs->addTab(stake, tr("Stake From Vault"));

    // Claim old coins: everything moves into a vault of this wallet, which the claim rule requires.
    // The vault key comes from this wallet's own HD key, so the normal wallet backup covers it.
    auto* claim = new QWidget;
    auto* clv = new QVBoxLayout(claim);
    clv->addWidget(wrapLabel(tr("Coins carried over from the Komodo chain can only move into a quantum vault. This moves your whole "
                                "balance into a vault of this wallet in one step. The vault key comes from this wallet, so your normal "
                                "wallet backup covers it. Old style coins freeze the block after the quantum canary is spent, or at the "
                                "ten year backstop if it never is, so claim early.")));
    auto* clGo = new QPushButton(tr("Claim Everything Into My Vault"));
    auto* clPhrase = new QPushButton(tr("Show Vault Recovery Words"));
    auto* clWords = wrapLabel("", "dlgMono");
    auto* clStatus = wrapLabel("");
    clv->addWidget(clGo);
    clv->addWidget(clPhrase);
    clv->addWidget(clWords);
    clv->addWidget(clStatus);
    clv->addStretch();
    clWords->setVisible(false);
    connect(clGo, &QPushButton::clicked, d, [=, this] {
        try {
            const double bal = rpc("getbalance", UniValue(UniValue::VARR)).get_real();
            if (bal <= 0) { clStatus->setText(tr("No spendable balance to claim yet.")); return; }
            UniValue lp(UniValue::VARR);
            lp.push_back("claim");
            const std::string addr = rpc("getnewvaultaddress", lp).get_str();
            if (QMessageBox::question(d, tr("Claim"), tr("Move %1 THC into your vault %2?").arg(fmtThc(bal, 8), QString::fromStdString(addr))) != QMessageBox::Yes) return;
            UniValue p(UniValue::VARR);
            p.push_back(addr);
            p.push_back(UniValue(bal));
            p.push_back("");
            p.push_back("");
            p.push_back(true); // fee comes out of the amount
            UniValue r = rpc("sendtoaddress", p);
            clStatus->setText(tr("<b style='color:%1'>Claimed.</b> Transaction %2. The coins stay in this wallet's balance, now post quantum protected.")
                                  .arg(C_G300, QString::fromStdString(r.get_str())));
            refresh();
        } catch (...) {
            clStatus->setText(rpcError(std::current_exception()));
        }
    });
    connect(clPhrase, &QPushButton::clicked, d, [=, this] {
        if (QMessageBox::warning(d, tr("Vault recovery words"),
                tr("Anyone who sees these 24 words can take every vault coin in this wallet. Make sure nobody can see your screen. "
                   "Write them on paper; never type them into a website or a chat. Show them now?"),
                QMessageBox::Yes | QMessageBox::No) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestFreshUnlock(d)); // always asks, even while kept unlocked
        if (!ctx.isValid()) return;
        try {
            clWords->setText(QString::fromStdString(rpc("getvaultphrase", UniValue(UniValue::VARR)).get_str()));
            clWords->setVisible(true);
        } catch (...) {
            clStatus->setText(rpcError(std::current_exception()));
        }
    });
    tabs->addTab(claim, tr("Claim Old Coins"));
    d->resize(720, 660);
    d->show();
}

void ThcToolsPage::jackpots()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Jackpots"), &v);
    auto* odds = new QTableWidget(4, 3);
    odds->setHorizontalHeaderLabels({tr("Block type"), tr("How often"), tr("Pays")});
    const QStringList rows[4] = {{"Normal", "Most blocks", "0.9 THC"}, {"Lucky", "1 in 200", "3x the normal reward"},
                                 {"Wildcard", "1 in 2,700, about once a day", "1,000 THC on top"}, {"Mega", "1 in 27,000, about every 10 days", "9,000 THC on top"}};
    for (int r = 0; r < 4; ++r)
        for (int c = 0; c < 3; ++c) odds->setItem(r, c, new QTableWidgetItem(rows[r][c]));
    odds->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
    odds->verticalHeader()->setVisible(false);
    odds->setEditTriggers(QAbstractItemView::NoEditTriggers);
    odds->setFixedHeight(170);
    v->addWidget(odds);
    v->addWidget(wrapLabel(tr("Nobody can pick a jackpot. Each block's type comes from the block 100 before it. Rewards halve every 8 years.")));
    auto* summary = wrapLabel("", "dlgBig");
    v->addWidget(summary);
    auto* list = new QTableWidget(0, 3);
    list->setHorizontalHeaderLabels({tr("Block"), tr("Type"), tr("Reward")});
    list->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
    list->verticalHeader()->setVisible(false);
    list->setEditTriggers(QAbstractItemView::NoEditTriggers);
    v->addWidget(list);
    try {
        QApplication::setOverrideCursor(Qt::WaitCursor);
        int tip = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>();
        int megas = 0, wilds = 0, luckies = 0, lastMega = -1;
        const int lo = std::max(RewardStart(), tip - 30000);
        for (int h = tip; h >= lo; --h) {
            UniValue p(UniValue::VARR);
            p.push_back(h);
            UniValue r = rpc("getthcblockinfo", p, false);
            const std::string k = r["kind"].get_str();
            if (k == "normal") continue;
            if (k == "mega") { ++megas; if (lastMega < 0) lastMega = h; }
            else if (k == "wildcard") ++wilds;
            else ++luckies;
            if (list->rowCount() < 200) {
                int row = list->rowCount();
                list->insertRow(row);
                list->setItem(row, 0, new QTableWidgetItem(QLocale(QLocale::English).toString(h)));
                auto* kind = new QTableWidgetItem(QString::fromStdString(k).toUpper());
                if (k == "mega") kind->setForeground(QColor(C_GOLD2));
                else if (k == "wildcard") kind->setForeground(QColor(C_G300));
                list->setItem(row, 1, kind);
                list->setItem(row, 2, new QTableWidgetItem(QString::fromStdString(r["reward"].getValStr()) + " THC"));
            }
        }
        QApplication::restoreOverrideCursor();
        summary->setText(lastMega < 0 ? tr("No mega block yet in the last %1 blocks").arg(QLocale(QLocale::English).toString(tip - lo + 1))
                                      : tr("Last mega: block %1, %2 blocks ago").arg(QLocale(QLocale::English).toString(lastMega), QLocale(QLocale::English).toString(tip - lastMega)));
        v->addWidget(wrapLabel(tr("Last %1 blocks: %2 megas, %3 wildcards, %4 lucky blocks.").arg(QLocale(QLocale::English).toString(tip - lo + 1)).arg(megas).arg(wilds).arg(luckies)));
    } catch (...) {
        QApplication::restoreOverrideCursor();
        summary->setText(rpcError(std::current_exception()));
    }
    d->resize(680, 720);
    d->show();
}

void ThcToolsPage::networkVote()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Network Vote"), &v);
    bool shown = false;
    try {
        UniValue r = rpc("getvotes", UniValue(UniValue::VARR), false);
        if (r.isArray() && r.size() > 0) {
            auto* t = new QTableWidget(r.size(), 4);
            t->setHorizontalHeaderLabels({tr("Setting"), tr("Proposed"), tr("Yes so far"), tr("Ends at block")});
            for (size_t i = 0; i < r.size(); ++i) {
                t->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(r[i]["setting"].getValStr())));
                t->setItem(i, 1, new QTableWidgetItem(QString::fromStdString(r[i]["proposed"].getValStr())));
                t->setItem(i, 2, new QTableWidgetItem(QString::fromStdString(r[i]["yes_percent"].getValStr()) + "%"));
                t->setItem(i, 3, new QTableWidgetItem(QString::fromStdString(r[i]["end_height"].getValStr())));
            }
            t->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
            v->addWidget(t);
            shown = true;
        }
    } catch (...) {
    }
    if (!shown) {
        auto* big = wrapLabel(tr("No vote is open right now"), "dlgBig");
        v->addWidget(big);
        v->addWidget(wrapLabel(tr("When a vote on a network setting opens, it shows up here and as a banner in this wallet. "
                                  "Voting is one click: your staking coins vote yes or no, and only coins already staking before the vote opened count.")));
        v->addWidget(wrapLabel(tr("Proposed rules: technical settings only, hard limits on every setting, at most 2x change per vote, "
                                  "a majority of all staking coins needed, a notice week, two weeks of voting and a two week delay. "
                                  "Supply can never be voted on. The community decides whether the vote system ships at all."), "dlgWarn"));
    }
    auto* row = new QHBoxLayout;
    auto* say = new QPushButton(tr("Share Your Opinion"));
    row->addStretch();
    row->addWidget(say);
    v->addLayout(row);
    connect(say, &QPushButton::clicked, this, [this] { openUrl(WEBSITE + "/#say"); });
    d->show();
}

void ThcToolsPage::myStaking()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("My Staking"), &v);
    try {
        UniValue s = rpc("getstakinginfo", UniValue(UniValue::VARR));
        const bool on = s["staking"].isBool() && s["staking"].get_bool();
        auto* big = wrapLabel(on ? tr("Staking is ON") : tr("Staking is OFF"), "dlgBig");
        v->addWidget(big);
        double w = s["weight"].isNum() ? s["weight"].get_real() / 1e8 : 0;
        double nw = s["netstakeweight"].isNum() ? s["netstakeweight"].get_real() / 1e8 : 0;
        qint64 et = s["expectedtime"].isNum() ? s["expectedtime"].getInt<int64_t>() : 0;
        v->addWidget(wrapLabel(tr("Your staking weight: <b>%1 THC</b>").arg(fmtThc(w, 2))));
        v->addWidget(wrapLabel(tr("Whole network staking: <b>%1 THC</b>").arg(fmtThc(nw, 0))));
        if (nw > 0) v->addWidget(wrapLabel(tr("Your share of blocks: <b>%1%</b>").arg(QString::number(w / nw * 100, 'f', 4))));
        v->addWidget(wrapLabel(et > 0 ? tr("Expected time to your next block: <b>%1</b>").arg(et < 3600 ? tr("%1 minutes").arg(et / 60 + 1) : et < 172800 ? tr("%1 hours").arg(et / 3600) : tr("%1 days").arg(et / 86400))
                                      : on ? tr("Working out your next reward time. Check back in a few minutes.") : tr("Keep this wallet open and unlocked for staking to start.")));
        v->addWidget(wrapLabel(tr("Every block you stake is a jackpot ticket: lucky 1 in 200, wildcard 1 in 2,700, mega 1 in 27,000."), "dlgWarn"));
    } catch (...) {
        v->addWidget(wrapLabel(rpcError(std::current_exception())));
    }
    auto* row = new QHBoxLayout;
    auto* open = new QPushButton(tr("Open Staking Page"));
    row->addStretch();
    row->addWidget(open);
    v->addLayout(row);
    connect(open, &QPushButton::clicked, d, [this, d] { Q_EMIT gotoStake(); d->close(); });
    d->show();
}

// ---------------------------------------------------------------------------------------------
// CONNECT: messages, payment links, sign in, notary

namespace {
QString shortAddr(const QString& a)
{
    return a.size() > 22 ? a.left(12) + QStringLiteral("…") + a.right(8) : a;
}
QString when(int64_t t)
{
    return QDateTime::fromSecsSinceEpoch(t).toString("MMM d  h:mm ap");
}
QPushButton* ghostButton(const QString& text)
{
    auto* b = new QPushButton(text);
    b->setObjectName("ghost");
    return b;
}
//! Hex of "THCN": the marker in front of a notarized file hash.
const QString NOTARY_TAG = QStringLiteral("54484e43");
} // namespace

void ThcToolsPage::rpcAsync(QWidget* owner, std::string method, UniValue params, std::function<void(const UniValue&, const QString&)> done)
{
    QPointer<QWidget> guard(owner);
    std::thread([this, guard, method = std::move(method), params = std::move(params), done = std::move(done)] {
        UniValue r;
        QString err;
        try {
            r = rpc(method, params);
        } catch (...) {
            err = rpcError(std::current_exception());
        }
        QMetaObject::invokeMethod(qApp, [guard, done, r, err] { if (guard) done(r, err); }, Qt::QueuedConnection);
    }).detach();
}

void ThcToolsPage::messages()
{
    if (!walletModel) { QMessageBox::information(this, tr("Messages"), tr("Open a wallet first.")); return; }
    // Messages are decrypted with keys from the vault seed, so the wallet stays unlocked while this window is open.
    std::shared_ptr<WalletModel::UnlockContext> unlock(new WalletModel::UnlockContext(walletModel->requestUnlock()));
    if (!unlock->isValid()) return;

    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Messages"), &v);
    d->setMinimumSize(900, 660);
    connect(d, &QObject::destroyed, this, [unlock] {});

    auto* sub = wrapLabel(tr("End to end encrypted with ML-KEM-768 and signed by your vault key. Free: no fee and nothing on chain. "
                             "Each message takes your computer a few seconds of work, which is what keeps spam out. "
                             "Messages from people you have not talked to wait in Requests."));
    v->addWidget(sub);

    auto* idRow = new QHBoxLayout;
    auto* myAddr = new QLabel(tr("Messaging is off"));
    myAddr->setObjectName("dlgMono");
    myAddr->setTextInteractionFlags(Qt::TextSelectableByMouse);
    auto* copyMine = ghostButton(tr("Copy My Address"));
    auto* turnOn = new QPushButton(tr("Turn On Messaging"));
    auto* refreshBtn = ghostButton(tr("Refresh"));
    idRow->addWidget(myAddr, 1);
    idRow->addWidget(copyMine);
    idRow->addWidget(turnOn);
    idRow->addWidget(refreshBtn);
    v->addLayout(idRow);
    auto* stats = new QLabel;
    stats->setObjectName("thcCardSub");
    stats->setStyleSheet(QString("color: %1; font-size: 13px;").arg(C_MUTED));
    v->addWidget(stats);

    auto* tabs = new QTabWidget;
    v->addWidget(tabs, 1);

    // Write tab
    auto* write = new QWidget;
    auto* wv = new QVBoxLayout(write);
    auto* to = new QLineEdit;
    to->setPlaceholderText(tr("To: vault address (thc1z...)"));
    auto* body = new QPlainTextEdit;
    body->setPlaceholderText(tr("Write your message"));
    auto* wRow = new QHBoxLayout;
    auto* counter = new QLabel("0 / 4000");
    auto* keep = new QComboBox;
    keep->addItem(tr("Deliver within 1 day"), 1);
    keep->addItem(tr("Deliver within 3 days"), 3);
    keep->addItem(tr("Deliver within 7 days"), 7);
    keep->setCurrentIndex(2);
    keep->setStyleSheet(QString("QComboBox { background: %1; color: white; border: 1px solid %2; border-radius: 8px; padding: 6px; }").arg(C_CARD, C_BORDER));
    auto* sendBtn = new QPushButton(tr("Send Message"));
    wRow->addWidget(counter);
    wRow->addStretch();
    wRow->addWidget(keep);
    wRow->addWidget(sendBtn);
    auto* wStatus = wrapLabel("");
    wv->addWidget(to);
    wv->addWidget(body, 1);
    wv->addLayout(wRow);
    wv->addWidget(wStatus);
    connect(body, &QPlainTextEdit::textChanged, d, [body, counter] {
        const int n = body->toPlainText().toUtf8().size();
        counter->setText(QString("%1 / 4000").arg(n));
        counter->setStyleSheet(n > 4000 ? "color: #ff8a80;" : "");
    });

    // Folder tabs share one builder.
    struct Folder {
        QString name;
        QTableWidget* table;
        QPlainTextEdit* reader;
        std::vector<UniValue> rows;
    };
    auto folders = std::make_shared<std::vector<std::shared_ptr<Folder>>>();
    auto refreshAll = std::make_shared<std::function<void()>>();

    auto makeFolder = [&, d](const QString& name, const QString& label) {
        auto f = std::make_shared<Folder>();
        f->name = name;
        auto* w = new QWidget;
        auto* fv = new QVBoxLayout(w);
        f->table = new QTableWidget(0, 3);
        f->table->setHorizontalHeaderLabels({name == "sent" ? tr("To") : tr("From"), tr("When"), tr("Message")});
        f->table->horizontalHeader()->setStretchLastSection(true);
        f->table->verticalHeader()->setVisible(false);
        f->table->setSelectionBehavior(QAbstractItemView::SelectRows);
        f->table->setSelectionMode(QAbstractItemView::SingleSelection);
        f->table->setEditTriggers(QAbstractItemView::NoEditTriggers);
        f->table->setColumnWidth(0, 230);
        f->table->setColumnWidth(1, 150);
        f->reader = new QPlainTextEdit;
        f->reader->setReadOnly(true);
        f->reader->setMaximumHeight(170);
        f->reader->setPlaceholderText(tr("Pick a message to read it"));
        fv->addWidget(f->table, 1);
        fv->addWidget(f->reader);
        auto* br = new QHBoxLayout;
        br->addStretch();
        auto current = [f]() -> const UniValue* {
            const int r = f->table->currentRow();
            return r >= 0 && r < (int)f->rows.size() ? &f->rows[r] : nullptr;
        };
        if (name == "inbox") {
            auto* reply = new QPushButton(tr("Reply"));
            br->addWidget(reply);
            connect(reply, &QPushButton::clicked, d, [=] {
                if (auto* m = current()) { to->setText(QString::fromStdString((*m)["from"].get_str())); tabs->setCurrentWidget(write); body->setFocus(); }
            });
        }
        if (name == "requests") {
            auto* accept = new QPushButton(tr("Accept Sender"));
            br->addWidget(accept);
            connect(accept, &QPushButton::clicked, d, [=] {
                auto* m = current();
                if (!m) return;
                UniValue p(UniValue::VARR);
                p.push_back((*m)["from"].get_str());
                p.push_back("accept");
                try { rpc("messagecontact", p); } catch (...) { QMessageBox::warning(d, tr("Messages"), rpcError(std::current_exception())); }
                (*refreshAll)();
            });
        }
        if (name != "sent") {
            auto* block = ghostButton(tr("Block Sender"));
            br->addWidget(block);
            connect(block, &QPushButton::clicked, d, [=] {
                auto* m = current();
                if (!m) return;
                const QString from = QString::fromStdString((*m)["from"].get_str());
                if (QMessageBox::question(d, tr("Block"), tr("Block %1? Their messages are deleted and anything new from them is dropped.").arg(shortAddr(from))) != QMessageBox::Yes) return;
                UniValue p(UniValue::VARR);
                p.push_back(from.toStdString());
                p.push_back("block");
                try { rpc("messagecontact", p); } catch (...) { QMessageBox::warning(d, tr("Messages"), rpcError(std::current_exception())); }
                (*refreshAll)();
            });
        }
        auto* del = ghostButton(tr("Delete"));
        br->addWidget(del);
        connect(del, &QPushButton::clicked, d, [=] {
            auto* m = current();
            if (!m) return;
            UniValue p(UniValue::VARR);
            p.push_back((*m)["id"].getInt<int64_t>());
            try { rpc("deletemessage", p); } catch (...) {}
            (*refreshAll)();
        });
        fv->addLayout(br);
        connect(f->table, &QTableWidget::currentCellChanged, d, [f](int row) {
            if (row < 0 || row >= (int)f->rows.size()) { f->reader->clear(); return; }
            const UniValue& m = f->rows[row];
            const bool sent = f->name == "sent";
            f->reader->setPlainText(QString("%1 %2\n%3\n\n%4")
                                        .arg(sent ? QObject::tr("To") : QObject::tr("From"), QString::fromStdString(m[sent ? "to" : "from"].get_str()),
                                             when(m["time"].getInt<int64_t>()), QString::fromStdString(m["text"].get_str())));
        });
        tabs->addTab(w, label);
        folders->push_back(f);
    };
    makeFolder("inbox", tr("Inbox"));
    makeFolder("requests", tr("Requests"));
    makeFolder("sent", tr("Sent"));
    tabs->addTab(write, tr("Write"));

    // Blocked tab
    auto* blockedW = new QWidget;
    auto* bv = new QVBoxLayout(blockedW);
    bv->addWidget(wrapLabel(tr("Anything these addresses send is dropped before it reaches you.")));
    auto* blockedList = new QTableWidget(0, 1);
    blockedList->setHorizontalHeaderLabels({tr("Blocked address")});
    blockedList->horizontalHeader()->setStretchLastSection(true);
    blockedList->verticalHeader()->setVisible(false);
    blockedList->setEditTriggers(QAbstractItemView::NoEditTriggers);
    blockedList->setSelectionBehavior(QAbstractItemView::SelectRows);
    auto* unblock = ghostButton(tr("Unblock"));
    bv->addWidget(blockedList, 1);
    bv->addWidget(unblock, 0, Qt::AlignRight);
    tabs->addTab(blockedW, tr("Blocked"));

    *refreshAll = [=]() {
        UniValue info;
        try { info = rpc("getmessaginginfo", UniValue(UniValue::VARR)); } catch (...) { stats->setText(rpcError(std::current_exception())); return; }
        const bool on = info["enabled"].isBool() && info["enabled"].get_bool();
        const QString addr = info["address"].isStr() ? QString::fromStdString(info["address"].get_str()) : QString();
        myAddr->setText(on ? addr : tr("Messaging is off. Turn it on so people can write to you."));
        turnOn->setVisible(!on);
        copyMine->setEnabled(on);
        sendBtn->setEnabled(on);
        const int unread = info["unread"].isNum() ? info["unread"].getInt<int>() : 0;
        const int req = info["requests"].isNum() ? info["requests"].getInt<int>() : 0;
        const int mult = info["work_multiplier"].getInt<int>();
        stats->setText(tr("%1 unread · %2 waiting in Requests · node holds %3 messages and %4 keys%5")
                           .arg(unread).arg(req).arg(info["pool_messages"].getInt<int>()).arg(info["pool_keys"].getInt<int>())
                           .arg(mult > 1 ? tr(" · network busy, %1x work per message").arg(mult) : QString()));
        tabs->setTabText(0, unread ? tr("Inbox (%1)").arg(unread) : tr("Inbox"));
        tabs->setTabText(1, req ? tr("Requests (%1)").arg(req) : tr("Requests"));
        if (!on) return;
        for (auto& f : *folders) {
            UniValue p(UniValue::VARR);
            p.push_back(f->name.toStdString());
            p.push_back(200);
            UniValue list;
            try { list = rpc("listmessages", p); } catch (...) { continue; }
            const int keepRow = f->table->currentRow();
            f->rows = list.getValues();
            f->table->setRowCount(f->rows.size());
            for (size_t i = 0; i < f->rows.size(); ++i) {
                const UniValue& m = f->rows[i];
                const bool sent = f->name == "sent";
                QString text = QString::fromStdString(m["text"].get_str()).simplified();
                if (text.size() > 90) text = text.left(90) + QStringLiteral("…");
                QStringList cells{shortAddr(QString::fromStdString(m[sent ? "to" : "from"].get_str())), when(m["time"].getInt<int64_t>()), text};
                for (int c = 0; c < 3; ++c) {
                    auto* it = new QTableWidgetItem(cells[c]);
                    if (!m["read"].get_bool()) { QFont fnt = it->font(); fnt.setBold(true); it->setFont(fnt); }
                    f->table->setItem(i, c, it);
                }
            }
            if (keepRow >= 0 && keepRow < (int)f->rows.size()) f->table->selectRow(keepRow);
        }
        UniValue p(UniValue::VARR);
        p.push_back("");
        p.push_back("list");
        try {
            const UniValue c = rpc("messagecontact", p);
            blockedList->setRowCount(c["blocked"].size());
            for (size_t i = 0; i < c["blocked"].size(); ++i) blockedList->setItem(i, 0, new QTableWidgetItem(QString::fromStdString(c["blocked"][i].get_str())));
        } catch (...) {}
    };

    // Opening a folder marks what is shown as read.
    connect(tabs, &QTabWidget::currentChanged, d, [=](int idx) {
        if (idx < 0 || idx >= (int)folders->size()) return;
        UniValue p(UniValue::VARR);
        p.push_back((*folders)[idx]->name.toStdString());
        p.push_back(200);
        p.push_back(true);
        try { rpc("listmessages", p); } catch (...) {}
    });
    connect(unblock, &QPushButton::clicked, d, [=] {
        const int r = blockedList->currentRow();
        if (r < 0) return;
        UniValue p(UniValue::VARR);
        p.push_back(blockedList->item(r, 0)->text().toStdString());
        p.push_back("unblock");
        try { rpc("messagecontact", p); } catch (...) {}
        (*refreshAll)();
    });
    connect(copyMine, &QPushButton::clicked, d, [myAddr] { QApplication::clipboard()->setText(myAddr->text()); });
    connect(refreshBtn, &QPushButton::clicked, d, [refreshAll] { (*refreshAll)(); });
    connect(turnOn, &QPushButton::clicked, d, [=] {
        turnOn->setEnabled(false);
        turnOn->setText(tr("Publishing your key..."));
        rpcAsync(d, "enablemessaging", UniValue(UniValue::VARR), [=](const UniValue&, const QString& err) {
            turnOn->setEnabled(true);
            turnOn->setText(tr("Turn On Messaging"));
            if (!err.isEmpty()) QMessageBox::warning(d, tr("Messages"), err);
            (*refreshAll)();
        });
    });
    connect(sendBtn, &QPushButton::clicked, d, [=] {
        const QString addr = to->text().trimmed();
        const QString text = body->toPlainText();
        if (addr.isEmpty() || text.trimmed().isEmpty()) { wStatus->setText(tr("Add an address and a message.")); return; }
        if (text.toUtf8().size() > 4000) { wStatus->setText(tr("Too long. 4000 bytes at most.")); return; }
        sendBtn->setEnabled(false);
        wStatus->setText(tr("Encrypting and doing the anti spam work. This takes a few seconds..."));
        UniValue p(UniValue::VARR);
        p.push_back(addr.toStdString());
        p.push_back(text.toStdString());
        p.push_back(keep->currentData().toInt());
        rpcAsync(d, "sendmessage", p, [=](const UniValue& r, const QString& err) {
            sendBtn->setEnabled(true);
            if (!err.isEmpty()) { wStatus->setText(QString("<b style='color:#ff8a80'>%1</b>").arg(err.toHtmlEscaped())); return; }
            wStatus->setText(tr("<b style='color:%1'>Sent.</b> Took %2 seconds of work.").arg(C_G300).arg(r["work_seconds"].get_real(), 0, 'f', 1));
            body->clear();
            (*refreshAll)();
        });
    });

    auto* timer = new QTimer(d);
    connect(timer, &QTimer::timeout, d, [refreshAll] { (*refreshAll)(); });
    timer->start(20000);
    (*refreshAll)();
    d->show();
}

void ThcToolsPage::paymentLink()
{
    if (!walletModel) { QMessageBox::information(this, tr("Payment Link"), tr("Open a wallet first.")); return; }
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Payment Link"), &v);
    d->setMinimumWidth(760);
    v->addWidget(wrapLabel(tr("Make a link or QR code someone can pay with in one tap. It fills in the address, amount and note in their "
                              "THC wallet. Paste the link in a chat, an invoice or your website, or print the QR at a counter.")));
    auto* row = new QHBoxLayout;
    auto* left = new QVBoxLayout;
    auto* addr = new QLineEdit;
    addr->setPlaceholderText(tr("Pay to (vault address)"));
    auto* fresh = ghostButton(tr("New Vault Address"));
    auto* addrRow = new QHBoxLayout;
    addrRow->addWidget(addr, 1);
    addrRow->addWidget(fresh);
    auto* amount = new QLineEdit;
    amount->setPlaceholderText(tr("Amount in THC (optional)"));
    auto* label = new QLineEdit;
    label->setPlaceholderText(tr("Your name or shop (optional)"));
    auto* note = new QLineEdit;
    note->setPlaceholderText(tr("Note, for example: Invoice 1042 (optional)"));
    auto* link = new QPlainTextEdit;
    link->setReadOnly(true);
    link->setLineWrapMode(QPlainTextEdit::WidgetWidth);
    link->setWordWrapMode(QTextOption::WrapAnywhere);
    link->setFixedHeight(92);
    link->setStyleSheet("font-family: monospace; font-size: 13px;");
    auto* btns = new QHBoxLayout;
    auto* copyLink = new QPushButton(tr("Copy Link"));
    auto* saveQr = ghostButton(tr("Save QR Image"));
    btns->addWidget(copyLink);
    btns->addWidget(saveQr);
    btns->addStretch();
    left->addLayout(addrRow);
    left->addWidget(amount);
    left->addWidget(label);
    left->addWidget(note);
    left->addWidget(new QLabel(tr("Link")));
    left->addWidget(link);
    left->addLayout(btns);
    left->addStretch();
    auto* qr = new QRImageWidget;
    qr->setFixedSize(340, 340);
    qr->setAlignment(Qt::AlignCenter);
    qr->setStyleSheet("background: white; border-radius: 12px;");
    row->addLayout(left, 1);
    row->addWidget(qr, 0, Qt::AlignTop);
    v->addLayout(row);
    auto* status = wrapLabel("");
    v->addWidget(status);

    auto update = [=] {
        SendCoinsRecipient r;
        r.address = addr->text().trimmed();
        r.label = label->text().trimmed();
        r.message = note->text().trimmed();
        r.amount = 0;
        status->clear();
        if (!amount->text().trimmed().isEmpty() && !BitcoinUnits::parse(BitcoinUnits::Unit::BTC, amount->text().trimmed(), &r.amount)) {
            status->setText(tr("That amount is not a number."));
        }
        if (r.address.isEmpty()) { link->clear(); qr->setQR(""); return; }
        const QString uri = GUIUtil::formatBitcoinURI(r);
        link->setPlainText(uri);
        qr->setQR(uri, shortAddr(r.address));
    };
    connect(addr, &QLineEdit::textChanged, d, update);
    connect(amount, &QLineEdit::textChanged, d, update);
    connect(label, &QLineEdit::textChanged, d, update);
    connect(note, &QLineEdit::textChanged, d, update);
    auto newAddr = [=] {
        UniValue p(UniValue::VARR);
        p.push_back("Payment link");
        p.push_back(true); // reuse the newest address if nothing was paid to it yet
        try { addr->setText(QString::fromStdString(rpc("getnewvaultaddress", p).get_str())); } catch (...) { status->setText(rpcError(std::current_exception())); }
    };
    connect(fresh, &QPushButton::clicked, d, newAddr);
    connect(copyLink, &QPushButton::clicked, d, [=] { QApplication::clipboard()->setText(link->toPlainText()); status->setText(tr("Link copied.")); });
    connect(saveQr, &QPushButton::clicked, d, [qr] { qr->saveImage(); });
    newAddr();
    d->show();
}

void ThcToolsPage::signIn()
{
    if (!walletModel) { QMessageBox::information(this, tr("Sign In With THC"), tr("Open a wallet first.")); return; }
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Sign In With THC"), &v);
    d->setMinimumWidth(760);
    auto* tabs = new QTabWidget;
    v->addWidget(tabs);

    // Sign
    auto* sw = new QWidget;
    auto* sv = new QVBoxLayout(sw);
    sv->addWidget(wrapLabel(tr("A website that supports Sign In With THC shows you a sign in code. Paste it here. Your wallet signs it with a "
                               "post quantum vault key and gives you a reply to paste back. No password, nothing sent on chain, no coins move.")));
    auto* challenge = new QPlainTextEdit;
    challenge->setPlaceholderText(tr("Paste the sign in code from the website"));
    challenge->setMaximumHeight(110);
    auto* site = wrapLabel("", "dlgWarn");
    site->setVisible(false);
    auto* addr = new QLineEdit;
    addr->setPlaceholderText(tr("Sign as (vault address)"));
    auto* signBtn = new QPushButton(tr("Sign"));
    auto* reply = new QPlainTextEdit;
    reply->setReadOnly(true);
    reply->setPlaceholderText(tr("Your reply appears here"));
    reply->setMaximumHeight(120);
    auto* copyReply = ghostButton(tr("Copy Reply"));
    auto* sstatus = wrapLabel("");
    sv->addWidget(challenge);
    sv->addWidget(site);
    sv->addWidget(addr);
    sv->addWidget(signBtn, 0, Qt::AlignLeft);
    sv->addWidget(reply);
    sv->addWidget(copyReply, 0, Qt::AlignLeft);
    sv->addWidget(sstatus);
    tabs->addTab(sw, tr("Sign In"));

    // Default to the wallet's messaging identity (first vault address) when it can be read.
    try {
        const UniValue info = rpc("getmessaginginfo", UniValue(UniValue::VARR));
        if (info["address"].isStr()) addr->setText(QString::fromStdString(info["address"].get_str()));
    } catch (...) {}

    connect(challenge, &QPlainTextEdit::textChanged, d, [=] {
        const QStringList lines = challenge->toPlainText().trimmed().split('\n');
        if (challenge->toPlainText().trimmed().isEmpty()) { site->setVisible(false); return; }
        site->setVisible(true);
        if (lines.size() >= 3 && lines[0].trimmed() == "THC login v1") {
            site->setText(tr("You are signing in to <b>%1</b>. Only continue if that is the site you are on.").arg(lines[1].trimmed().toHtmlEscaped()));
        } else {
            site->setText(tr("This is not a THC sign in code. Only sign text you have read and understand."));
        }
    });
    connect(signBtn, &QPushButton::clicked, d, [=] {
        const QString msg = challenge->toPlainText().trimmed();
        if (msg.isEmpty() || addr->text().trimmed().isEmpty()) { sstatus->setText(tr("Paste a code and pick an address.")); return; }
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        UniValue p(UniValue::VARR);
        p.push_back(addr->text().trimmed().toStdString());
        p.push_back(msg.toStdString());
        try {
            const std::string sig = rpc("signmessage", p).get_str();
            UniValue out(UniValue::VOBJ);
            out.pushKV("address", addr->text().trimmed().toStdString());
            out.pushKV("signature", sig);
            reply->setPlainText(QString::fromStdString(out.write()));
            sstatus->setText(tr("<b style='color:%1'>Signed.</b> Copy the reply into the website.").arg(C_G300));
        } catch (...) {
            sstatus->setText(rpcError(std::current_exception()));
        }
    });
    connect(copyReply, &QPushButton::clicked, d, [=] { QApplication::clipboard()->setText(reply->toPlainText()); sstatus->setText(tr("Reply copied.")); });

    // Verify
    auto* vw = new QWidget;
    auto* vv = new QVBoxLayout(vw);
    vv->addWidget(wrapLabel(tr("Check that a message was signed by a vault address. Works for sign in replies and any signed text.")));
    auto* vaddr = new QLineEdit;
    vaddr->setPlaceholderText(tr("Address"));
    auto* vmsg = new QPlainTextEdit;
    vmsg->setPlaceholderText(tr("The exact message that was signed"));
    vmsg->setMaximumHeight(110);
    auto* vsig = new QPlainTextEdit;
    vsig->setPlaceholderText(tr("Signature, or the whole reply"));
    vsig->setMaximumHeight(110);
    auto* vbtn = new QPushButton(tr("Verify"));
    auto* vres = new QLabel;
    vres->setObjectName("dlgBig");
    vv->addWidget(vaddr);
    vv->addWidget(vmsg);
    vv->addWidget(vsig);
    vv->addWidget(vbtn, 0, Qt::AlignLeft);
    vv->addWidget(vres);
    tabs->addTab(vw, tr("Verify"));
    connect(vbtn, &QPushButton::clicked, d, [=] {
        std::string a = vaddr->text().trimmed().toStdString();
        std::string sig = vsig->toPlainText().trimmed().toStdString();
        UniValue parsed;
        if (parsed.read(sig) && parsed.isObject()) {   // a pasted reply
            if (parsed["signature"].isStr()) sig = parsed["signature"].get_str();
            if (a.empty() && parsed["address"].isStr()) a = parsed["address"].get_str();
        }
        UniValue p(UniValue::VARR);
        p.push_back(a);
        p.push_back(sig);
        p.push_back(vmsg->toPlainText().trimmed().toStdString());
        try {
            const bool ok = rpc("verifymessage", p, false).get_bool();
            vres->setText(ok ? tr("Valid signature") : tr("Not valid"));
            vres->setStyleSheet(ok ? QString("color: %1;").arg(C_G300) : "color: #ff8a80;");
        } catch (...) {
            vres->setText(rpcError(std::current_exception()));
            vres->setStyleSheet("color: #ff8a80; font-size: 14px;");
        }
    });
    d->show();
}

void ThcToolsPage::notarize()
{
    if (!walletModel) { QMessageBox::information(this, tr("Notarize a File"), tr("Open a wallet first.")); return; }
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Notarize a File"), &v);
    d->setMinimumWidth(760);
    auto* tabs = new QTabWidget;
    v->addWidget(tabs);

    auto hashFile = [](const QString& path) -> QString {
        QFile f(path);
        if (!f.open(QIODevice::ReadOnly)) return {};
        QCryptographicHash h(QCryptographicHash::Sha256);
        h.addData(&f);
        return QString::fromLatin1(h.result().toHex());
    };

    // Stamp
    auto* sw = new QWidget;
    auto* sv = new QVBoxLayout(sw);
    sv->addWidget(wrapLabel(tr("Puts the file's SHA-256 fingerprint in a THC transaction. The file itself never leaves your computer. "
                               "Later anyone can check the file against the stamp and see the date it was made. Costs one normal transaction fee.")));
    auto* pick = new QPushButton(tr("Choose File"));
    auto* fileLbl = wrapLabel(tr("No file chosen"));
    auto* hashLbl = wrapLabel("", "dlgMono");
    hashLbl->setVisible(false);
    auto* stamp = new QPushButton(tr("Stamp On Chain"));
    stamp->setEnabled(false);
    auto* receipt = new QPlainTextEdit;
    receipt->setReadOnly(true);
    receipt->setVisible(false);
    receipt->setMinimumHeight(170);
    auto* saveReceipt = ghostButton(tr("Save Receipt"));
    saveReceipt->setVisible(false);
    auto* sstatus = wrapLabel("");
    sv->addWidget(pick, 0, Qt::AlignLeft);
    sv->addWidget(fileLbl);
    sv->addWidget(hashLbl);
    sv->addWidget(stamp, 0, Qt::AlignLeft);
    sv->addWidget(sstatus);
    sv->addWidget(receipt);
    sv->addWidget(saveReceipt, 0, Qt::AlignLeft);
    sv->addStretch();
    tabs->addTab(sw, tr("Stamp a File"));
    auto chosen = std::make_shared<QString>();
    auto digest = std::make_shared<QString>();
    connect(pick, &QPushButton::clicked, d, [=] {
        const QString path = QFileDialog::getOpenFileName(d, tr("Choose a file to stamp"));
        if (path.isEmpty()) return;
        *chosen = path;
        *digest = hashFile(path);
        fileLbl->setText(QFileInfo(path).fileName());
        hashLbl->setText(tr("Fingerprint (SHA-256)\n%1").arg(*digest));
        hashLbl->setVisible(true);
        stamp->setEnabled(!digest->isEmpty());
        receipt->setVisible(false);
        saveReceipt->setVisible(false);
        sstatus->clear();
    });
    connect(stamp, &QPushButton::clicked, d, [=] {
        if (digest->isEmpty()) return;
        if (QMessageBox::question(d, tr("Stamp"), tr("Stamp the fingerprint of %1 on chain? This sends one transaction with a small fee.").arg(QFileInfo(*chosen).fileName())) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        UniValue out(UniValue::VOBJ);
        out.pushKV("data", QString(NOTARY_TAG + *digest).toStdString());
        UniValue outs(UniValue::VARR);
        outs.push_back(out);
        UniValue p(UniValue::VARR);
        p.push_back(outs);
        try {
            const UniValue r = rpc("send", p);
            const QString txid = QString::fromStdString(r["txid"].get_str());
            receipt->setPlainText(tr("HempCoin THC notary receipt\nFile: %1\nSHA-256: %2\nTransaction: %3\nStamped: %4\nCheck it: Notarize a File > Check a File, or %5/tx/%3")
                                      .arg(QFileInfo(*chosen).fileName(), *digest, txid, QDateTime::currentDateTime().toString(Qt::ISODate), EXPLORER));
            receipt->setVisible(true);
            saveReceipt->setVisible(true);
            sstatus->setText(tr("<b style='color:%1'>Stamped.</b> It is final once the transaction is in a block, usually within a few minutes.").arg(C_G300));
        } catch (...) {
            sstatus->setText(rpcError(std::current_exception()));
        }
    });
    connect(saveReceipt, &QPushButton::clicked, d, [=] {
        const QString path = QFileDialog::getSaveFileName(d, tr("Save receipt"), QFileInfo(*chosen).fileName() + ".thc-receipt.txt");
        if (path.isEmpty()) return;
        QFile f(path);
        if (f.open(QIODevice::WriteOnly | QIODevice::Text)) QTextStream(&f) << receipt->toPlainText() << "\n";
    });

    // Check
    auto* cw = new QWidget;
    auto* cv = new QVBoxLayout(cw);
    cv->addWidget(wrapLabel(tr("Pick the file and paste the transaction from its receipt. Any change to the file, even one letter, makes it fail.")));
    auto* cpick = new QPushButton(tr("Choose File"));
    auto* cfile = wrapLabel(tr("No file chosen"));
    auto* ctx = new QLineEdit;
    ctx->setPlaceholderText(tr("Transaction ID from the receipt"));
    auto* cbtn = new QPushButton(tr("Check"));
    auto* cres = wrapLabel("");
    cv->addWidget(cpick, 0, Qt::AlignLeft);
    cv->addWidget(cfile);
    cv->addWidget(ctx);
    cv->addWidget(cbtn, 0, Qt::AlignLeft);
    cv->addWidget(cres);
    cv->addStretch();
    tabs->addTab(cw, tr("Check a File"));
    auto cdigest = std::make_shared<QString>();
    connect(cpick, &QPushButton::clicked, d, [=] {
        const QString path = QFileDialog::getOpenFileName(d, tr("Choose the file to check"));
        if (path.isEmpty()) return;
        *cdigest = hashFile(path);
        cfile->setText(tr("%1\nSHA-256 %2").arg(QFileInfo(path).fileName(), *cdigest));
    });
    connect(cbtn, &QPushButton::clicked, d, [=] {
        if (cdigest->isEmpty() || ctx->text().trimmed().isEmpty()) { cres->setText(tr("Pick a file and paste a transaction ID.")); return; }
        UniValue tx;
        int64_t blocktime = 0, confirmations = 0;
        try {
            // A wallet transaction first (your own stamps), then the node (needs -txindex for other people's).
            UniValue p(UniValue::VARR);
            p.push_back(ctx->text().trimmed().toStdString());
            p.push_back(false);
            p.push_back(true);
            const UniValue w = rpc("gettransaction", p);
            tx = w["decoded"];
            if (w["blocktime"].isNum()) blocktime = w["blocktime"].getInt<int64_t>();
            confirmations = w["confirmations"].getInt<int64_t>();
        } catch (...) {
            try {
                UniValue p(UniValue::VARR);
                p.push_back(ctx->text().trimmed().toStdString());
                p.push_back(true);
                tx = rpc("getrawtransaction", p, false);
                if (tx["blocktime"].isNum()) blocktime = tx["blocktime"].getInt<int64_t>();
                if (tx["confirmations"].isNum()) confirmations = tx["confirmations"].getInt<int64_t>();
            } catch (...) {
                cres->setText(tr("Transaction not found. If it is not one of yours, this node needs -txindex=1, or check it on the explorer."));
                return;
            }
        }
        const std::string want = QString("6a24" + NOTARY_TAG + *cdigest).toStdString();
        bool match = false;
        for (const auto& o : tx["vout"].getValues()) {
            if (o["scriptPubKey"]["hex"].isStr() && o["scriptPubKey"]["hex"].get_str() == want) match = true;
        }
        if (match) {
            cres->setText(tr("<span style='font-size:22px; color:%1'><b>Match.</b></span><br>This exact file was stamped %2.")
                              .arg(C_G300, confirmations > 0 && blocktime ? tr("on %1 (%2 confirmations)").arg(QDateTime::fromSecsSinceEpoch(blocktime).toString("MMMM d, yyyy h:mm ap")).arg(confirmations)
                                                                          : tr("and is waiting to go into a block")));
        } else {
            cres->setText(tr("<span style='font-size:22px; color:#ff8a80'><b>No match.</b></span><br>That transaction does not hold this file's fingerprint. The file changed or it is the wrong transaction."));
        }
    });
    d->show();
}


// ---------------------------------------------------------------------------------------------
// PROTECT: guarded vaults, approvals, scam shield, AI agent payments

namespace {
QStringList addressLines(const QString& text)
{
    QStringList out;
    for (const QString& l : text.split(QRegularExpression("[\\s,]+"), Qt::SkipEmptyParts)) out << l.trimmed();
    return out;
}
UniValue toArray(const QStringList& l)
{
    UniValue a(UniValue::VARR);
    for (const auto& x : l) a.push_back(x.toStdString());
    return a;
}
QTableWidget* plainTable(const QStringList& headers)
{
    auto* t = new QTableWidget(0, headers.size());
    t->setHorizontalHeaderLabels(headers);
    t->horizontalHeader()->setStretchLastSection(true);
    t->verticalHeader()->setVisible(false);
    t->setSelectionBehavior(QAbstractItemView::SelectRows);
    t->setSelectionMode(QAbstractItemView::SingleSelection);
    t->setEditTriggers(QAbstractItemView::NoEditTriggers);
    return t;
}
QString outputsText(const UniValue& outs)
{
    QStringList parts;
    for (const auto& o : outs.getValues()) {
        const QString amt = QLocale(QLocale::English).toString(o["amount"].get_real(), 'f', 2);
        parts << (o["back_to_vault"].get_bool() ? QObject::tr("%1 THC back to the vault").arg(amt)
                                                : QObject::tr("%1 THC to %2").arg(amt, QString::fromStdString(o["address"].get_str())));
    }
    return parts.join("\n");
}
} // namespace

void ThcToolsPage::guardedVault(int tab)
{
    if (!walletModel) { QMessageBox::information(this, tr("Guarded Vault"), tr("Open a wallet first.")); return; }
    std::shared_ptr<WalletModel::UnlockContext> unlock(new WalletModel::UnlockContext(walletModel->requestUnlock()));
    if (!unlock->isValid()) return;
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Guarded Vault"), &v);
    d->setMinimumSize(960, 680);
    connect(d, &QObject::destroyed, this, [unlock] {});
    v->addWidget(wrapLabel(tr("Coins in a guarded vault move only with your key plus one approver: your other computer or someone you trust "
                              "taps Approve in their THC wallet. A thief with just your key gets nothing. If you lose your wallet, your "
                              "guardians can send the coins to your new wallet once they have rested for the waiting period you pick.")));
    auto* tabs = new QTabWidget;
    v->addWidget(tabs, 1);
    auto refreshAll = std::make_shared<std::function<void()>>();

    // My vaults
    auto* mw = new QWidget;
    auto* mv = new QVBoxLayout(mw);
    auto* mine = plainTable({tr("Name"), tr("Balance"), tr("Approvers"), tr("Guardians"), tr("Wait"), tr("Address")});
    mine->setColumnWidth(0, 120);
    mine->setColumnWidth(1, 130);
    mine->setColumnWidth(2, 90);
    mine->setColumnWidth(3, 110);
    mine->setColumnWidth(4, 80);
    mv->addWidget(mine, 1);
    auto* moveBox = new QFrame;
    auto* mb = new QHBoxLayout(moveBox);
    auto* mTo = new QLineEdit;
    mTo->setPlaceholderText(tr("Move to address"));
    auto* mAmt = new QLineEdit;
    mAmt->setPlaceholderText(tr("Amount"));
    mAmt->setMaximumWidth(140);
    auto* mNote = new QLineEdit;
    mNote->setPlaceholderText(tr("Note for your approver"));
    auto* mGo = new QPushButton(tr("Ask to Move"));
    auto* mCopy = ghostButton(tr("Copy Address"));
    mb->addWidget(mTo, 3);
    mb->addWidget(mAmt, 1);
    mb->addWidget(mNote, 2);
    mb->addWidget(mGo);
    mb->addWidget(mCopy);
    mv->addWidget(moveBox);
    auto* mStatus = wrapLabel("");
    mv->addWidget(mStatus);
    // Recovery records: what lets the 24 words bring a guarded vault back.
    auto* recBox = new QFrame;
    auto* rb = new QHBoxLayout(recBox);
    rb->setContentsMargins(0, 0, 0, 0);
    auto* recLbl = wrapLabel("");
    auto* recGo = new QPushButton(tr("Save Recovery Records"));
    rb->addWidget(recLbl, 1);
    rb->addWidget(recGo);
    recBox->hide();
    mv->addWidget(recBox);
    tabs->addTab(mw, tr("My Vaults"));
    auto vaultRows = std::make_shared<std::vector<UniValue>>();

    // New vault
    auto* nw = new QWidget;
    auto* nv = new QVBoxLayout(nw);
    auto* nName = new QLineEdit;
    nName->setPlaceholderText(tr("Name, for example: Savings"));
    auto* nAppr = new QPlainTextEdit;
    nAppr->setPlaceholderText(tr("Approvers: messaging addresses, one per line (your laptop wallet, your partner). Any one of them plus you can move coins."));
    nAppr->setMaximumHeight(90);
    auto* nGuard = new QPlainTextEdit;
    nGuard->setPlaceholderText(tr("Guardians: messaging addresses, one per line (family, a friend, your lawyer, your laptop). They can recover if you lose access."));
    nGuard->setMaximumHeight(110);
    auto* nRow = new QHBoxLayout;
    auto* nReq = new QSpinBox;
    nReq->setRange(1, 7);
    nReq->setValue(2);
    nReq->setPrefix(tr("Guardians needed: "));
    auto* nDays = new QSpinBox;
    nDays->setRange(1, 24);
    nDays->setValue(14);
    nDays->setPrefix(tr("Waiting period: "));
    nDays->setSuffix(tr(" days"));
    for (auto* sb : {nReq, nDays}) sb->setStyleSheet(QString("QSpinBox { background: %1; color: white; border: 1px solid %2; border-radius: 8px; padding: 6px; }").arg(C_CARD, C_BORDER));
    nRow->addWidget(nReq);
    nRow->addWidget(nDays);
    nRow->addStretch();
    auto* nGo = new QPushButton(tr("Create Guarded Vault"));
    auto* nStatus = wrapLabel("");
    nv->addWidget(nName);
    nv->addWidget(nAppr);
    nv->addWidget(nGuard);
    nv->addLayout(nRow);
    nv->addWidget(wrapLabel(tr("Everyone you list must have messaging turned on. They each get an invite message. "
                               "Pick guardians who don't know each other well, and need at least 2, so no one person can take the coins."), "dlgWarn"));
    nv->addWidget(nGo, 0, Qt::AlignLeft);
    nv->addWidget(nStatus);
    nv->addStretch();
    tabs->addTab(nw, tr("New Vault"));

    // Approvals
    auto* aw = new QWidget;
    auto* av = new QVBoxLayout(aw);
    auto* appr = plainTable({tr("Request"), tr("Vault"), tr("From"), tr("Status"), tr("Where the coins go")});
    appr->setColumnWidth(0, 150);
    appr->setColumnWidth(1, 110);
    appr->setColumnWidth(2, 170);
    appr->setColumnWidth(3, 130);
    auto* aDetail = new QPlainTextEdit;
    aDetail->setReadOnly(true);
    aDetail->setMaximumHeight(140);
    aDetail->setPlaceholderText(tr("Pick a request to see exactly where the coins go"));
    auto* aRow = new QHBoxLayout;
    auto* aYes = new QPushButton(tr("Approve"));
    auto* aNo = ghostButton(tr("Decline"));
    aRow->addStretch();
    aRow->addWidget(aYes);
    aRow->addWidget(aNo);
    av->addWidget(appr, 1);
    av->addWidget(aDetail);
    av->addLayout(aRow);
    tabs->addTab(aw, tr("Approvals"));
    auto apprRows = std::make_shared<std::vector<UniValue>>();

    // Guarding
    auto* gw = new QWidget;
    auto* gv = new QVBoxLayout(gw);
    gv->addWidget(wrapLabel(tr("Vaults other people asked you to help protect. If the owner loses access, start a recovery here and "
                               "send the coins to their new wallet. The other guardians must agree, and the owner is told.")));
    auto* guarding = plainTable({tr("Vault"), tr("Owner"), tr("Your role"), tr("Address")});
    guarding->setColumnWidth(0, 130);
    guarding->setColumnWidth(1, 260);
    guarding->setColumnWidth(2, 160);
    auto* gRow = new QHBoxLayout;
    auto* gTo = new QLineEdit;
    gTo->setPlaceholderText(tr("Owner's new address"));
    auto* gGo = new QPushButton(tr("Start Recovery"));
    gRow->addWidget(gTo, 1);
    gRow->addWidget(gGo);
    auto* gStatus = wrapLabel("");
    gv->addWidget(guarding, 1);
    gv->addLayout(gRow);
    gv->addWidget(gStatus);
    tabs->addTab(gw, tr("I'm a Guardian"));
    auto guardRows = std::make_shared<std::vector<UniValue>>();

    *refreshAll = [=]() {
        try {
            const UniValue r = rpc("listguardedvaults", UniValue(UniValue::VARR));
            *vaultRows = r["owned"].getValues();
            mine->setRowCount(vaultRows->size());
            for (size_t i = 0; i < vaultRows->size(); ++i) {
                const UniValue& x = (*vaultRows)[i];
                QStringList cells{QString::fromStdString(x["name"].get_str()), fmtThc(x["balance"].get_real()) + " THC",
                                  QString::number(x["approvers"].size()),
                                  tr("%1 of %2").arg(x["required"].getInt<int>()).arg(x["guardians"].size()),
                                  tr("%1 days").arg(x["delay_days"].get_real(), 0, 'f', 0), QString::fromStdString(x["address"].get_str())};
                for (int c = 0; c < cells.size(); ++c) mine->setItem(i, c, new QTableWidgetItem(cells[c]));
            }
            if (!vaultRows->empty() && mine->currentRow() < 0) mine->selectRow(0);
            int missing = 0;
            for (const auto& x : *vaultRows) if (x["recovery_record"].isStr() && x["recovery_record"].get_str() == "missing") ++missing;
            recLbl->setText(tr("<b style='color:#ffb74d'>%n vault(s) cannot be restored from your 24 words yet.</b> A guarded vault's details "
                               "include other people's keys, so the wallet saves them on chain, encrypted so only your words can read them. "
                               "This costs a small fee.", "", missing));
            recBox->setVisible(missing > 0);
            *guardRows = r["guarding"].getValues();
            guarding->setRowCount(guardRows->size());
            for (size_t i = 0; i < guardRows->size(); ++i) {
                const UniValue& x = (*guardRows)[i];
                QStringList roles;
                for (const auto& ro : x["roles"].getValues()) roles << (ro.get_str() == "approver" ? tr("approver") : tr("guardian"));
                QStringList cells{QString::fromStdString(x["name"].get_str()), shortAddr(QString::fromStdString(x["owner"].get_str())), roles.join(", "), QString::fromStdString(x["address"].get_str())};
                for (int c = 0; c < cells.size(); ++c) guarding->setItem(i, c, new QTableWidgetItem(cells[c]));
            }
        } catch (...) {
            mStatus->setText(rpcError(std::current_exception()));
        }
        try {
            const UniValue r = rpc("listapprovals", UniValue(UniValue::VARR));
            *apprRows = r.getValues();
            appr->setRowCount(apprRows->size());
            int waiting = 0;
            for (size_t i = 0; i < apprRows->size(); ++i) {
                const UniValue& x = (*apprRows)[i];
                const bool in = x["dir"].get_str() == "in";
                const bool rec = x["kind"].get_str() == "recovery";
                const QString st = QString::fromStdString(x["status"].get_str());
                QString status = st == "pending" ? tr("Needs you") : st == "waiting" ? tr("Waiting for approval") : st == "sent" ? tr("Sent") :
                                 st == "approved" ? tr("You approved") : st == "declined" ? tr("Declined") : tr("Failed");
                if (in && st == "pending") ++waiting;
                QStringList cells{in ? (rec ? tr("Recovery to approve") : tr("Send to approve")) : (rec ? tr("Your recovery") : tr("Your send")),
                                  QString::fromStdString(x["vault_name"].isStr() ? x["vault_name"].get_str() : ""),
                                  in ? shortAddr(QString::fromStdString(x["from"].get_str())) : tr("You"), status,
                                  outputsText(x["outputs"]).replace('\n', "  ·  ")};
                for (int c = 0; c < cells.size(); ++c) {
                    auto* it = new QTableWidgetItem(cells[c]);
                    if (in && st == "pending") { QFont f = it->font(); f.setBold(true); it->setFont(f); }
                    appr->setItem(i, c, it);
                }
            }
            tabs->setTabText(2, waiting ? tr("Approvals (%1)").arg(waiting) : tr("Approvals"));
        } catch (...) {}
    };

    connect(appr, &QTableWidget::currentCellChanged, d, [=](int row) {
        if (row < 0 || row >= (int)apprRows->size()) { aDetail->clear(); return; }
        const UniValue& x = (*apprRows)[row];
        const bool in = x["dir"].get_str() == "in";
        QString t = (x["kind"].get_str() == "recovery" ? tr("Recovery of vault %1\n") : tr("Payment from vault %1\n")).arg(QString::fromStdString(x["vault"].get_str()));
        if (in) t += tr("Asked by %1\n").arg(QString::fromStdString(x["from"].get_str()));
        if (x["note"].isStr() && !x["note"].get_str().empty()) t += tr("Note: %1\n").arg(QString::fromStdString(x["note"].get_str()));
        t += "\n" + outputsText(x["outputs"]);
        if (x["txid"].isStr()) t += tr("\n\nTransaction %1").arg(QString::fromStdString(x["txid"].get_str()));
        if (x["error"].isStr()) t += tr("\n\nProblem: %1").arg(QString::fromStdString(x["error"].get_str()));
        aDetail->setPlainText(t);
        const bool pending = in && x["status"].get_str() == "pending";
        aYes->setEnabled(pending);
        aNo->setEnabled(pending);
    });
    auto answer = [=](bool yes) {
        const int row = appr->currentRow();
        if (row < 0 || row >= (int)apprRows->size()) return;
        const UniValue& x = (*apprRows)[row];
        if (yes && QMessageBox::question(d, tr("Approve"), tr("Approve this?\n\n%1\n\nOnly approve if the owner really asked you. Call them if unsure.").arg(outputsText(x["outputs"]))) != QMessageBox::Yes) return;
        UniValue p(UniValue::VARR);
        p.push_back(x["id"].get_str());
        p.push_back(yes);
        aYes->setEnabled(false);
        aNo->setEnabled(false);
        rpcAsync(d, "answerapproval", p, [=](const UniValue&, const QString& err) {
            if (!err.isEmpty()) QMessageBox::warning(d, tr("Approvals"), err);
            (*refreshAll)();
        });
    };
    connect(aYes, &QPushButton::clicked, d, [=] { answer(true); });
    connect(aNo, &QPushButton::clicked, d, [=] { answer(false); });

    connect(mCopy, &QPushButton::clicked, d, [=] {
        const int r = mine->currentRow();
        if (r >= 0 && r < (int)vaultRows->size()) QApplication::clipboard()->setText(QString::fromStdString((*vaultRows)[r]["address"].get_str()));
    });
    connect(mGo, &QPushButton::clicked, d, [=] {
        const int r = mine->currentRow();
        if (r < 0 || r >= (int)vaultRows->size()) { mStatus->setText(tr("Pick a vault first.")); return; }
        UniValue p(UniValue::VARR);
        p.push_back((*vaultRows)[r]["address"].get_str());
        p.push_back(mTo->text().trimmed().toStdString());
        p.push_back(mAmt->text().trimmed().toStdString());
        p.push_back(mNote->text().trimmed().toStdString());
        mGo->setEnabled(false);
        mStatus->setText(tr("Signing and sending the request to your approvers..."));
        rpcAsync(d, "guardedsend", p, [=](const UniValue& res, const QString& err) {
            mGo->setEnabled(true);
            if (!err.isEmpty()) { mStatus->setText(QString("<b style='color:#ff8a80'>%1</b>").arg(err.toHtmlEscaped())); return; }
            mStatus->setText(tr("<b style='color:%1'>Request sent</b> to %2 approver(s). The coins move as soon as one approves. Fee %3 THC.")
                                 .arg(C_G300).arg(res["asked"].size()).arg(QString::fromStdString(res["fee"].getValStr())));
            mTo->clear();
            mAmt->clear();
            mNote->clear();
            (*refreshAll)();
        });
    });
    connect(nGo, &QPushButton::clicked, d, [=] {
        const QStringList a = addressLines(nAppr->toPlainText()), g = addressLines(nGuard->toPlainText());
        if (a.isEmpty() || g.isEmpty()) { nStatus->setText(tr("Add at least one approver and one guardian.")); return; }
        UniValue p(UniValue::VARR);
        p.push_back(toArray(a));
        p.push_back(toArray(g));
        p.push_back(std::min(nReq->value(), (int)g.size()));
        p.push_back(nDays->value());
        p.push_back(nName->text().trimmed().isEmpty() ? std::string("Savings") : nName->text().trimmed().toStdString());
        nGo->setEnabled(false);
        nStatus->setText(tr("Creating the vault and sending invites..."));
        rpcAsync(d, "createguardedvault", p, [=](const UniValue& res, const QString& err) {
            nGo->setEnabled(true);
            if (!err.isEmpty()) { nStatus->setText(QString("<b style='color:#ff8a80'>%1</b>").arg(err.toHtmlEscaped())); return; }
            const std::string rec = res["recovery_record"].isStr() ? res["recovery_record"].get_str() : "";
            const bool saved = rec.size() == 64;
            nStatus->setText(tr("<b style='color:%1'>Created.</b> Send savings to %2. Invites went to %3 people.<br>%4")
                                 .arg(C_G300, QString::fromStdString(res["address"].get_str())).arg(res["invited"].size())
                                 .arg(saved ? tr("Its recovery record is saved: your 24 words can restore this vault.")
                                            : tr("<b style='color:#ffb74d'>Its recovery record is not saved yet</b> (this wallet needs a few THC for the fee). "
                                                 "Use Save Recovery Records on My Vaults once it has coins, or your 24 words alone cannot restore this vault.")));
            (*refreshAll)();
        });
    });
    connect(recGo, &QPushButton::clicked, d, [=, this] {
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            const UniValue r = rpc("publishvaultrecovery", UniValue(UniValue::VARR));
            int n = 0;
            for (const auto& x : r.getValues()) if (x["new"].get_bool()) ++n;
            mStatus->setText(tr("<b style='color:%1'>Saved %2 recovery record(s).</b> They confirm with the next block.").arg(C_G300).arg(n));
            (*refreshAll)();
        } catch (...) {
            mStatus->setText(rpcError(std::current_exception()));
        }
    });
    connect(gGo, &QPushButton::clicked, d, [=] {
        const int r = guarding->currentRow();
        if (r < 0 || r >= (int)guardRows->size()) { gStatus->setText(tr("Pick a vault first.")); return; }
        const UniValue x = (*guardRows)[r];
        if (gTo->text().trimmed().isEmpty()) { gStatus->setText(tr("Enter the owner's new address.")); return; }
        if (QMessageBox::warning(d, tr("Start recovery"), tr("Only do this if the owner told you they lost access, and you checked it is really them. "
                                                             "The owner gets a message. Continue?"), QMessageBox::Yes | QMessageBox::No) != QMessageBox::Yes) return;
        gStatus->setText(tr("Finding the vault's coins..."));
        // A guardian's wallet does not hold the vault, so ask the node which coins sit at its address.
        UniValue scan(UniValue::VARR);
        scan.push_back("start");
        UniValue objs(UniValue::VARR);
        objs.push_back("addr(" + x["address"].get_str() + ")");
        scan.push_back(objs);
        UniValue found;
        try { found = rpc("scantxoutset", scan, false); } catch (...) { gStatus->setText(rpcError(std::current_exception())); return; }
        UniValue utxos(UniValue::VARR);
        for (const auto& u : found["unspents"].getValues()) {
            UniValue o(UniValue::VOBJ);
            o.pushKV("txid", u["txid"]);
            o.pushKV("vout", u["vout"]);
            o.pushKV("amount", u["amount"]);
            utxos.push_back(o);
        }
        if (utxos.empty()) { gStatus->setText(tr("The vault is empty.")); return; }
        UniValue p(UniValue::VARR);
        p.push_back(x["address"].get_str());
        p.push_back(gTo->text().trimmed().toStdString());
        p.push_back(utxos);
        rpcAsync(d, "startrecovery", p, [=](const UniValue& res, const QString& err) {
            if (!err.isEmpty()) { gStatus->setText(QString("<b style='color:#ff8a80'>%1</b>").arg(err.toHtmlEscaped())); return; }
            const std::string st = res["status"].get_str();
            gStatus->setText(st == "sent" ? tr("<b style='color:%1'>Recovered.</b> Transaction %2").arg(C_G300, QString::fromStdString(res["txid"].get_str()))
                             : st == "failed" ? tr("<b style='color:#ff8a80'>Not yet:</b> %1").arg(QString::fromStdString(res["error"].get_str()))
                                              : tr("<b style='color:%1'>Recovery started.</b> The other guardians got a request to approve.").arg(C_G300));
            (*refreshAll)();
        });
    });

    auto* timer = new QTimer(d);
    connect(timer, &QTimer::timeout, d, [refreshAll] { (*refreshAll)(); });
    timer->start(20000);
    (*refreshAll)();
    tabs->setCurrentIndex(tab);
    d->show();
}

void ThcToolsPage::scamShield()
{
    if (!walletModel) { QMessageBox::information(this, tr("Scam Shield"), tr("Open a wallet first.")); return; }
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Scam Shield"), &v);
    d->setMinimumWidth(760);
    v->addWidget(wrapLabel(tr("Every send is checked before you confirm it. You get a warning for an address that looks like one you "
                              "used before but isn't (the most common trick), a first payment to someone new, and a send of more than half "
                              "your balance. Above your daily limit the Send button waits 10 seconds so you can think twice. "
                              "The shield guards the Send screen of this wallet. It is a safety prompt, not a lock: commands typed in the "
                              "console, and anyone with your password or 24 words, can still send.")));
    auto* limRow = new QHBoxLayout;
    auto* lim = new QLineEdit;
    lim->setPlaceholderText(tr("Daily limit in THC (0 = off)"));
    auto* save = new QPushButton(tr("Save Limit"));
    limRow->addWidget(lim, 1);
    limRow->addWidget(save);
    v->addLayout(limRow);
    auto* limInfo = wrapLabel("");
    v->addWidget(limInfo);
    v->addSpacing(8);
    v->addWidget(new QLabel(tr("Check an address before you pay it")));
    auto* chkRow = new QHBoxLayout;
    auto* addr = new QLineEdit;
    addr->setPlaceholderText(tr("Address"));
    auto* amt = new QLineEdit;
    amt->setPlaceholderText(tr("Amount"));
    amt->setMaximumWidth(150);
    auto* chk = new QPushButton(tr("Check"));
    chkRow->addWidget(addr, 1);
    chkRow->addWidget(amt);
    chkRow->addWidget(chk);
    v->addLayout(chkRow);
    auto* res = wrapLabel("");
    res->setMinimumHeight(150);
    res->setAlignment(Qt::AlignTop | Qt::AlignLeft);
    v->addWidget(res);
    d->setMinimumHeight(600);
    auto loadLimit = [=] {
        try {
            const UniValue r = rpc("getsendlimit", UniValue(UniValue::VARR));
            const double l = r["daily_limit"].get_real();
            limInfo->setText(l > 0 ? tr("Limit %1 THC a day. Sent in the last 24 hours: %2 THC.").arg(fmtThc(l), fmtThc(r["sent_last_24h"].get_real()))
                                   : tr("No daily limit set. Sent in the last 24 hours: %1 THC.").arg(fmtThc(r["sent_last_24h"].get_real())));
            if (l > 0) lim->setText(QString::number(l, 'f', 0));
        } catch (...) { limInfo->setText(rpcError(std::current_exception())); }
    };
    connect(save, &QPushButton::clicked, d, [=, this] {
        // Lowering or setting a first limit is always fine. Raising it or turning it off makes payments easier,
        // so it needs the password every time (a thief at an unlocked computer could do it otherwise).
        const double wanted = lim->text().trimmed().isEmpty() ? 0.0 : lim->text().trimmed().toDouble();
        double current = 0.0;
        try { current = rpc("getsendlimit", UniValue(UniValue::VARR))["daily_limit"].get_real(); } catch (...) {}
        std::unique_ptr<WalletModel::UnlockContext> ctx;
        if (current > 0 && (wanted <= 0 || wanted > current)) {
            ctx.reset(new WalletModel::UnlockContext(walletModel->requestFreshUnlock(d)));
            if (!ctx->isValid()) { limInfo->setText(tr("Not changed. Raising or removing the limit needs your password.")); return; }
        }
        UniValue p(UniValue::VARR);
        p.push_back(lim->text().trimmed().isEmpty() ? std::string("0") : lim->text().trimmed().toStdString());
        try { rpc("setsendlimit", p); } catch (...) { limInfo->setText(rpcError(std::current_exception())); return; }
        loadLimit();
    });
    connect(chk, &QPushButton::clicked, d, [=] {
        UniValue p(UniValue::VARR);
        p.push_back(addr->text().trimmed().toStdString());
        p.push_back(amt->text().trimmed().isEmpty() ? std::string("0") : amt->text().trimmed().toStdString());
        try {
            const UniValue r = rpc("checksend", p);
            if (r["warnings"].empty()) { res->setText(tr("<b style='color:%1'>No warnings.</b> You have paid this address before.").arg(C_G300)); return; }
            QString html;
            for (const auto& w : r["warnings"].getValues()) {
                const bool high = w["level"].get_str() == "high";
                html += QString("<p style='color:%1'><b>%2</b> %3</p>").arg(high ? "#ff8a80" : "#ffe6a8", high ? tr("Warning:") : tr("Note:"), QString::fromStdString(w["message"].get_str()).toHtmlEscaped());
            }
            res->setText(html);
        } catch (...) { res->setText(rpcError(std::current_exception())); }
    });
    loadLimit();
    d->show();
}

void ThcToolsPage::agentPayments()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("AI Agent Payments"), &v);
    d->setMinimumWidth(760);
    v->addWidget(wrapLabel(tr("The THC agent server lets an AI assistant (Claude, ChatGPT and others that support MCP) read the chain and, "
                              "if you allow it, pay websites that ask for payment with the x402 standard. It pays from a separate wallet "
                              "you fund, never this one, and only inside the limits below.")));
    v->addWidget(wrapLabel(tr("1. Make a separate wallet for the agent (File > Create Wallet, name it agent) and send it a small amount.\n"
                              "2. In the agent server's config set wallet = agent, per_payment_max, daily_max and allowed_sites.\n"
                              "3. Payments show up in that wallet's history with the site they paid. Empty it any time.")));
    v->addWidget(wrapLabel(tr("Spending is off until you turn it on. Keep only pocket money in the agent wallet: anything an AI can "
                              "spend, a bad website can try to trick it into spending."), "dlgWarn"));
    auto* open = new QPushButton(tr("Agent Server Instructions"));
    connect(open, &QPushButton::clicked, d, [this] { openUrl(WEBSITE + "/developers.html#agents"); });
    v->addWidget(open, 0, Qt::AlignLeft);
    d->show();
}


// ---------------------------------------------------------------------------------------------
// THC ON BASE

void ThcToolsPage::officialBase()
{
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Official THC on Base"), &v);
    d->setMinimumWidth(760);
    UniValue info;
    try { info = rpc("getbasebridgeinfo", UniValue(UniValue::VARR)); } catch (...) {}
    const bool live = info["enabled"].isBool() && info["enabled"].get_bool();
    if (!live) {
        v->addWidget(wrapLabel(tr("THC on Base is not live yet. It launches after the HempCoin mainnet, and its one official address will appear "
                                  "right here in your wallet and on hempcoin.org/official.html.")));
        v->addWidget(wrapLabel(tr("Until then, any token on Base, Ethereum or Solana calling itself THC or HempCoin is fake. Do not buy it."), "dlgWarn"));
        d->show();
        return;
    }
    const QString token = QString::fromStdString(info["base_token"].get_str());
    v->addWidget(wrapLabel(tr("This is the only real THC contract on Base. It is built into this wallet, so it can't be changed by a website, a message or a search result.")));
    auto* addr = new QLabel(token);
    addr->setObjectName("dlgBig");
    addr->setStyleSheet(QString("font-family: monospace; font-size: 20px; color: %1;").arg(C_G300));
    addr->setTextInteractionFlags(Qt::TextSelectableByMouse);
    v->addWidget(addr);
    auto* row = new QHBoxLayout;
    auto* copy = new QPushButton(tr("Copy Address"));
    auto* scan = ghostButton(tr("View on Basescan"));
    auto* site = ghostButton(tr("Check on hempcoin.org"));
    row->addWidget(copy);
    row->addWidget(scan);
    row->addWidget(site);
    row->addStretch();
    v->addLayout(row);
    v->addWidget(wrapLabel(tr("Before you buy, check that the contract address in your app matches this one, every character. Scammers make "
                              "tokens with the same name, symbol and logo. The address is the only thing they can't copy."), "dlgWarn"));
    v->addWidget(wrapLabel(tr("Bridge vault on the HempCoin chain: %1\nEvery THC on Base is backed by one THC locked there. Live check: hempcoin.org/reserves.html")
                               .arg(QString::fromStdString(info["bridge_address"].get_str()))));
    connect(copy, &QPushButton::clicked, d, [token] { QApplication::clipboard()->setText(token); });
    connect(scan, &QPushButton::clicked, d, [this, token] { openUrl("https://basescan.org/token/" + token); });
    connect(site, &QPushButton::clicked, d, [this] { openUrl(WEBSITE + "/official.html"); });
    d->show();
}

void ThcToolsPage::sendToBase()
{
    if (!walletModel) { QMessageBox::information(this, tr("Send to Base"), tr("Open a wallet first.")); return; }
    UniValue info;
    try { info = rpc("getbasebridgeinfo", UniValue(UniValue::VARR)); } catch (...) {}
    if (!(info["enabled"].isBool() && info["enabled"].get_bool())) { officialBase(); return; }
    const QString token = QString::fromStdString(info["base_token"].get_str());
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Send to Base"), &v);
    d->setMinimumWidth(760);
    v->addWidget(wrapLabel(tr("Your THC is locked in the official bridge vault and the same amount of THC appears at your Base address in about "
                              "an hour (120 confirmations; very large amounts wait about 4.5 hours). Then it shows in Coinbase Wallet, the Coinbase app, "
                              "MetaMask and Phantom, and you can trade or hold it there. Bring it back any time from hempcoin.org/bridge.html.\n\n"
                              "Use a Base address from a wallet you control. Never an exchange deposit address: exchanges may not credit THC "
                              "sent this way, and it could be lost.")));
    auto* to = new QLineEdit;
    to->setPlaceholderText(tr("Your Base address (starts with 0x). In Coinbase Wallet, MetaMask or Phantom, copy your Base or Ethereum address."));
    auto* amt = new QLineEdit;
    amt->setPlaceholderText(tr("Amount of THC (at least 1)"));
    auto* go = new QPushButton(tr("Send to Base"));
    auto* status = wrapLabel("");
    v->addWidget(to);
    v->addWidget(amt);
    v->addWidget(go, 0, Qt::AlignLeft);
    v->addWidget(wrapLabel(tr("It arrives as THC from the official contract %1. Never send THC to anyone who says they will 'bridge it for you'.").arg(token), "dlgWarn"));
    v->addWidget(status);
    connect(go, &QPushButton::clicked, d, [=] {
        const QString a = to->text().trimmed(), n = amt->text().trimmed();
        if (a.isEmpty() || n.isEmpty()) { status->setText(tr("Add your Base address and an amount.")); return; }
        if (QMessageBox::question(d, tr("Send to Base"), tr("Move %1 THC to Base?\n\nArrives at: %2\nToken: %3 (official)\n\nThis can't be undone from here; "
                                                             "to come back, redeem on Base.").arg(n, a, token)) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        UniValue p(UniValue::VARR);
        p.push_back(a.toStdString());
        p.push_back(n.toStdString());
        try {
            const UniValue r = rpc("sendtobase", p);
            status->setText(tr("<b style='color:%1'>Sent.</b> It shows at your Base address after 120 confirmations, about an hour. Deposit %2")
                                .arg(C_G300, QString::fromStdString(r["txid"].get_str())));
            to->clear();
            amt->clear();
        } catch (...) {
            status->setText(QString("<b style='color:#ff8a80'>%1</b>").arg(rpcError(std::current_exception()).toHtmlEscaped()));
        }
    });
    d->show();
}

void ThcToolsPage::buyGuide()
{
    openUrl(WEBSITE + "/buy.html");
}

// ======================================================================================================
// THC: tokens and NFTs made easy. Fixed templates (contracts/templates), always from and to vaults.
// ======================================================================================================
namespace {
std::string abiWord(const arith_uint256& v) { return ArithToUint256(v).GetHex(); }   // big endian, 64 hex
std::string abiAddr(const std::string& id40) { return std::string(24, '0') + id40; }
// ABI encode a list of arguments: strings are dynamic, everything else is a 64 hex word already.
std::string abiEncode(const std::vector<std::pair<bool, std::string>>& args)
{
    std::string head, tail;
    const size_t base = 32 * args.size();
    for (const auto& [is_str, v] : args) {
        if (!is_str) { head += v; continue; }
        head += abiWord(arith_uint256(base + tail.size() / 2));
        tail += abiWord(arith_uint256(v.size())) + HexStr(v);
        tail += std::string(((32 - v.size() % 32) % 32) * 2, '0');
    }
    return head + tail;
}
// "1,000,000.5" with `decimals` into the token's whole units. False if it is not a number or does not fit.
bool parseAmount(QString s, int decimals, arith_uint256& out)
{
    s.remove(',').remove(' ');
    const QStringList parts = s.split('.');
    if (parts.size() > 2 || parts[0].isEmpty()) return false;
    QString frac = parts.size() == 2 ? parts[1] : QString();
    if (frac.size() > decimals) return false;
    const QString digits = parts[0] + frac + QString(decimals - frac.size(), '0');
    if (digits.size() > 70 || !QRegularExpression("^[0-9]+$").match(digits).hasMatch()) return false;
    out = 0;
    for (QChar c : digits) { out *= 10; out += (unsigned)(c.toLatin1() - '0'); }
    return out > 0;
}
std::string decodeAbiString(const std::string& hex)
{
    if (hex.size() < 128) return {};
    const uint64_t len = std::stoull(hex.substr(64 + 48, 16), nullptr, 16);
    if (len > 4096 || hex.size() < 128 + len * 2) return {};
    const auto b = ParseHex(hex.substr(128, len * 2));
    return std::string(b.begin(), b.end());
}
// A vault address or a 40 hex contract ID into the 40 hex ID; empty if neither.
std::string toContractId(const std::string& s)
{
    if (s.size() == 40 && IsHex(s)) return ToLower(s);
    const CTxDestination d = DecodeDestination(s);
    if (IsVaultContractSender(d)) {
        const auto& prog = std::get<WitnessUnknown>(d).GetWitnessProgram();
        return HexStr(std::vector<unsigned char>(prog.begin(), prog.begin() + 20));
    }
    return {};
}
} // namespace

void ThcToolsPage::tokensHub()
{
    if (!walletModel) return;
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Tokens and NFTs"), &v);
    v->addWidget(wrapLabel(tr("Make your own token or NFT collection in a few clicks. Everything is made from and kept in your post quantum vault, "
                              "so only your vault key can move it.")));
    struct Item { QString title, text; void (ThcToolsPage::*fn)(); };
    const Item items[] = {
        {tr("Create a Token"), tr("Your own coin on THC: pick a name, a symbol and how many. A fixed supply nobody can change."), &ThcToolsPage::createTokenDialog},
        {tr("Create an NFT Collection"), tr("A collection you mint items into, each with a link to its picture."), &ThcToolsPage::createCollectionDialog},
        {tr("Mint an NFT"), tr("Add an item to one of your collections and send it to anyone."), &ThcToolsPage::mintNftDialog},
        {tr("My NFTs"), tr("See and send the NFTs in your vaults."), &ThcToolsPage::myNftsDialog},
        {tr("Find tokens sent to me"), tr("Tokens other people sent to your vaults that are not in your list yet."), &ThcToolsPage::findTokensDialog},
        {tr("Send a token to many"), tr("Hand out a token to a list of vaults in one go."), &ThcToolsPage::sendToManyPick},
    };
    for (const Item& it : items) {
        auto* row = new QHBoxLayout;
        auto* b = new QPushButton(it.title);
        b->setMinimumWidth(230);
        auto fn = it.fn;
        connect(b, &QPushButton::clicked, this, [this, fn] { (this->*fn)(); });
        row->addWidget(b);
        row->addWidget(wrapLabel(it.text), 1);
        v->addLayout(row);
    }
    v->addWidget(wrapLabel(tr("Anyone can make tokens and NFTs on THC. Ones made by other people are not checked or backed by HempCoin."), "dlgWarn"));
    auto* close = new QPushButton(tr("Close"));
    close->setObjectName("ghost");
    connect(close, &QPushButton::clicked, d, &QDialog::close);
    v->addWidget(close, 0, Qt::AlignRight);
    d->show();
}

// Vaults with coins to pay a contract fee, largest first, as "X THC ready in addr".
static void fillPayingVaults(ThcToolsPage* page, const std::function<UniValue(const std::string&, const UniValue&)>& rpcf, QComboBox* box, double min_thc)
{
    box->clear();
    UniValue p(UniValue::VARR); p.push_back(1); p.push_back(9999999);
    const UniValue u = rpcf("listunspent", p);
    std::map<std::string, double> total;
    for (size_t i = 0; i < u.size(); ++i) {
        const UniValue& o = u[i];
        if (!o["spendable"].get_bool()) continue;
        const std::string spk = o["scriptPubKey"].get_str();
        if (spk.size() != 68 || spk.compare(0, 4, "5220") != 0) continue;
        total[o["address"].get_str()] += o["amount"].get_real();
    }
    std::vector<std::pair<double, std::string>> list;
    for (const auto& [a, amt] : total) if (amt >= min_thc) list.emplace_back(amt, a);
    std::sort(list.rbegin(), list.rend());
    for (const auto& [amt, a] : list)
        box->addItem(QObject::tr("%1 THC ready in %2").arg(fmtThc(amt), QString::fromStdString(a)), QString::fromStdString(a));
    (void)page;
}

void ThcToolsPage::createTokenDialog()
{
    if (!walletModel) return;
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Create a Token"), &v);
    v->addWidget(wrapLabel(tr("Your token is made from your vault and the whole supply goes to that vault. The supply is fixed for good: nobody, "
                              "you included, can make more, freeze anyone or change the rules later.")));
    auto* grid = new QGridLayout;
    auto* name = new QLineEdit; name->setPlaceholderText(tr("For example: Garden Coin")); name->setMaxLength(64);
    auto* sym = new QLineEdit; sym->setPlaceholderText(tr("For example: GARDEN")); sym->setMaxLength(12);
    auto* supply = new QLineEdit; supply->setPlaceholderText(tr("For example: 1,000,000"));
    auto* dec = new QSpinBox; dec->setRange(0, 18); dec->setValue(8);
    auto* vault = new QComboBox;
    grid->addWidget(new QLabel(tr("Name")), 0, 0); grid->addWidget(name, 0, 1);
    grid->addWidget(new QLabel(tr("Symbol")), 1, 0); grid->addWidget(sym, 1, 1);
    grid->addWidget(new QLabel(tr("How many")), 2, 0); grid->addWidget(supply, 2, 1);
    grid->addWidget(new QLabel(tr("Decimal places")), 3, 0); grid->addWidget(dec, 3, 1);
    grid->addWidget(new QLabel(tr("Make it from")), 4, 0); grid->addWidget(vault, 4, 1);
    v->addLayout(grid);
    v->addWidget(wrapLabel(tr("Fee: at most 1 THC, paid from the vault above. The part not used comes back to it.")));
    v->addWidget(wrapLabel(tr("Tokens made by users are not checked or backed by HempCoin. Never promise anyone a price or a profit."), "dlgWarn"));
    connect(sym, &QLineEdit::textEdited, sym, [sym](const QString& t) { sym->setText(t.toUpper()); });
    auto rpcf = [this](const std::string& m, const UniValue& p) { return rpc(m, p); };
    try { fillPayingVaults(this, rpcf, vault, 1.5); } catch (...) {}
    auto* create = new QPushButton(tr("Create Token"));
    v->addWidget(create, 0, Qt::AlignRight);
    if (vault->count() == 0) {
        create->setEnabled(false);
        v->addWidget(wrapLabel(tr("You need at least 1.5 THC in a vault to pay the fee. Receive some THC first."), "dlgWarn"));
    }
    connect(create, &QPushButton::clicked, d, [=, this] {
        const std::string n = name->text().trimmed().toStdString(), s = sym->text().trimmed().toStdString();
        arith_uint256 amount;
        if (n.empty() || s.empty()) { QMessageBox::warning(d, tr("Create a Token"), tr("Give the token a name and a symbol.")); return; }
        if (!parseAmount(supply->text(), dec->value(), amount)) {
            QMessageBox::warning(d, tr("Create a Token"), tr("How many: a whole number above 0 (or with at most %1 decimal places).").arg(dec->value())); return;
        }
        if (QMessageBox::question(d, tr("Create a Token"), tr("Create %1 %2 (%3) in your vault?\n\nThis can not be undone or changed later.")
                .arg(supply->text().trimmed(), QString::fromStdString(s), QString::fromStdString(n))) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            const std::string args = abiEncode({{true, n}, {true, s}, {false, abiWord(arith_uint256(dec->value()))}, {false, abiWord(amount)}});
            UniValue p(UniValue::VARR);
            p.push_back(std::string(THC_TOKEN_CODE) + args);
            p.push_back(2500000);
            p.push_back(UniValue());
            p.push_back(vault->currentData().toString().toStdString());
            const UniValue r = rpc("createcontract", p);
            const std::string addr = r["address"].get_str();
            interfaces::TokenInfo ti;
            ti.contract_address = addr; ti.token_name = n; ti.token_symbol = s; ti.decimals = dec->value();
            ti.sender_address = vault->currentData().toString().toStdString();
            walletModel->wallet().addTokenEntry(ti);
            d->close();
            QMessageBox::information(this, tr("Token created"),
                tr("%1 (%2) is on its way. It shows in QRC Tokens after the next block (about 32 seconds).\n\nToken contract address:\n%3\n\n"
                   "Share this address so others can add your token.").arg(QString::fromStdString(n), QString::fromStdString(s), QString::fromStdString(addr)));
        } catch (...) {
            QMessageBox::warning(d, tr("Create a Token"), tr("The token was not created: %1").arg(rpcError(std::current_exception())));
        }
    });
    d->show();
}

// Every vault this wallet holds: receive addresses and change vaults (coins, staking rewards and fees often land in
// new change vaults, and a token or NFT belongs to the vault that paid for it). Map of contract ID -> vault address.
static std::map<std::string, std::string> ownVaultIds(const std::function<UniValue(const std::string&, const UniValue&)>& rpcf)
{
    std::map<std::string, std::string> out;
    auto add = [&](const std::string& a) { const std::string id = toContractId(a); if (!id.empty()) out.emplace(id, a); };
    try {
        UniValue p(UniValue::VARR); p.push_back(0); p.push_back(true);
        const UniValue r = rpcf("listreceivedbyaddress", p);
        for (size_t i = 0; i < r.size(); ++i) add(r[i]["address"].get_str());
    } catch (...) {}
    try {
        const UniValue g = rpcf("listaddressgroupings", UniValue(UniValue::VARR));
        for (size_t i = 0; i < g.size(); ++i)
            for (size_t j = 0; j < g[i].size(); ++j) add(g[i][j][0].get_str());
    } catch (...) {}
    return out;
}

static QString collectionsKey(WalletModel* m) { return "thcCollections/" + QString::fromStdString(Params().GetChainTypeString()) + "/" + m->getWalletName(); }

void ThcToolsPage::createCollectionDialog()
{
    if (!walletModel) return;
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Create an NFT Collection"), &v);
    v->addWidget(wrapLabel(tr("A collection holds the NFTs you mint. Each item gets a number and a link to its picture and description "
                              "(an ipfs:// or https:// link). Only the link goes on the chain, never the picture.")));
    auto* grid = new QGridLayout;
    auto* name = new QLineEdit; name->setPlaceholderText(tr("For example: Garden Art")); name->setMaxLength(64);
    auto* sym = new QLineEdit; sym->setPlaceholderText(tr("For example: GART")); sym->setMaxLength(12);
    auto* maxn = new QSpinBox; maxn->setRange(0, 1000000); maxn->setValue(0); maxn->setSpecialValueText(tr("No limit"));
    auto* vault = new QComboBox;
    grid->addWidget(new QLabel(tr("Name")), 0, 0); grid->addWidget(name, 0, 1);
    grid->addWidget(new QLabel(tr("Symbol")), 1, 0); grid->addWidget(sym, 1, 1);
    grid->addWidget(new QLabel(tr("Most items ever")), 2, 0); grid->addWidget(maxn, 2, 1);
    grid->addWidget(new QLabel(tr("Make it from")), 3, 0); grid->addWidget(vault, 3, 1);
    v->addLayout(grid);
    v->addWidget(wrapLabel(tr("Fee: at most 1.5 THC. Only this vault can mint into the collection. Nobody can take an item back from its owner.")));
    connect(sym, &QLineEdit::textEdited, sym, [sym](const QString& t) { sym->setText(t.toUpper()); });
    auto rpcf = [this](const std::string& m, const UniValue& p) { return rpc(m, p); };
    try { fillPayingVaults(this, rpcf, vault, 2); } catch (...) {}
    auto* create = new QPushButton(tr("Create Collection"));
    v->addWidget(create, 0, Qt::AlignRight);
    if (vault->count() == 0) { create->setEnabled(false); v->addWidget(wrapLabel(tr("You need at least 2 THC in a vault to pay the fee."), "dlgWarn")); }
    connect(create, &QPushButton::clicked, d, [=, this] {
        const std::string n = name->text().trimmed().toStdString(), s = sym->text().trimmed().toStdString();
        if (n.empty() || s.empty()) { QMessageBox::warning(d, tr("Create an NFT Collection"), tr("Give the collection a name and a symbol.")); return; }
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            const std::string from = vault->currentData().toString().toStdString();
            UniValue p(UniValue::VARR);
            p.push_back(std::string(THC_COLLECTION_CODE) + abiEncode({{true, n}, {true, s}, {false, abiWord(arith_uint256(maxn->value()))}}));
            p.push_back(3500000); p.push_back(UniValue()); p.push_back(from);
            const std::string addr = rpc("createcontract", p)["address"].get_str();
            QSettings st;
            QStringList l = st.value(collectionsKey(walletModel)).toStringList();
            l << QString::fromStdString(addr + "|" + n + "|" + s + "|" + from);
            st.setValue(collectionsKey(walletModel), l);
            d->close();
            QMessageBox::information(this, tr("Collection created"),
                tr("%1 is on its way. You can mint into it after the next block (about 32 seconds).\n\nCollection address:\n%2")
                    .arg(QString::fromStdString(n), QString::fromStdString(addr)));
        } catch (...) {
            QMessageBox::warning(d, tr("Create an NFT Collection"), tr("The collection was not created: %1").arg(rpcError(std::current_exception())));
        }
    });
    d->show();
}

void ThcToolsPage::mintNftDialog()
{
    if (!walletModel) return;
    const QStringList cols = QSettings().value(collectionsKey(walletModel)).toStringList();
    if (cols.isEmpty()) { QMessageBox::information(this, tr("Mint an NFT"), tr("Create an NFT collection first.")); return; }
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Mint an NFT"), &v);
    auto* grid = new QGridLayout;
    auto* col = new QComboBox;
    for (const QString& c : cols) col->addItem(c.section('|', 1, 1) + " (" + c.section('|', 2, 2) + ")", c);
    auto* to = new QLineEdit; to->setPlaceholderText(tr("A thc1z vault address or a token and NFT ID. Empty: your own vault"));
    auto* link = new QLineEdit; link->setPlaceholderText(tr("ipfs://... or https://... (at most 256 characters)"));
    grid->addWidget(new QLabel(tr("Collection")), 0, 0); grid->addWidget(col, 0, 1);
    grid->addWidget(new QLabel(tr("Send it to")), 1, 0); grid->addWidget(to, 1, 1);
    grid->addWidget(new QLabel(tr("Link to picture")), 2, 0); grid->addWidget(link, 2, 1);
    v->addLayout(grid);
    v->addWidget(wrapLabel(tr("The link usually points to a small file that names the item and links its picture. Put the files on IPFS or your "
                              "own site first. Fee: well under 1 THC.")));
    auto* mint = new QPushButton(tr("Mint"));
    v->addWidget(mint, 0, Qt::AlignRight);
    connect(mint, &QPushButton::clicked, d, [=, this] {
        const QString c = col->currentData().toString();
        const std::string addr = c.section('|', 0, 0).toStdString(), creator = c.section('|', 3, 3).toStdString();
        const std::string l = link->text().trimmed().toStdString();
        const std::string dest = to->text().trimmed().isEmpty() ? creator : to->text().trimmed().toStdString();
        const std::string id = toContractId(dest);
        if (id.empty()) { QMessageBox::warning(d, tr("Mint an NFT"), tr("Send it to: use a thc1z vault address or a 40 character token and NFT ID.")); return; }
        if (l.empty() || l.size() > 256 || !(l.rfind("ipfs://", 0) == 0 || l.rfind("https://", 0) == 0)) {
            QMessageBox::warning(d, tr("Mint an NFT"), tr("The link must start with ipfs:// or https:// and be at most 256 characters.")); return;
        }
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            UniValue p(UniValue::VARR);
            p.push_back(addr);
            p.push_back(std::string(THC_SEL_MINT) + abiEncode({{false, abiAddr(id)}, {true, l}}));
            p.push_back(0); p.push_back(600000); p.push_back(UniValue()); p.push_back(creator);
            const UniValue r = rpc("sendtocontract", p);
            d->close();
            QMessageBox::information(this, tr("NFT minted"), tr("Your NFT is on its way and shows in My NFTs after the next block.\n\nTransaction: %1")
                .arg(QString::fromStdString(r["txid"].get_str())));
        } catch (...) {
            QMessageBox::warning(d, tr("Mint an NFT"), tr("Not minted: %1").arg(rpcError(std::current_exception())));
        }
    });
    d->show();
}

void ThcToolsPage::myNftsDialog()
{
    if (!walletModel) return;
    // This wallet's vaults and their contract IDs.
    const std::map<std::string, std::string> idToVault = ownVaultIds([this](const std::string& m, const UniValue& p) { return rpc(m, p); });
    // Collections: made here, added by hand, and found from transfers to our vaults (needs the event log, on by default on mainnet).
    std::set<std::string> cols;
    for (const QString& c : QSettings().value(collectionsKey(walletModel)).toStringList()) cols.insert(c.section('|', 0, 0).toStdString());
    for (const QString& c : QSettings().value(collectionsKey(walletModel) + "/watched").toStringList()) cols.insert(c.toStdString());
    for (const auto& [id, va] : idToVault) {
        try {
            UniValue topics(UniValue::VARR); topics.push_back(THC_TOPIC_TRANSFER); topics.push_back(UniValue()); topics.push_back(std::string(24, '0') + id);
            UniValue tf(UniValue::VOBJ); tf.pushKV("topics", topics);
            UniValue p(UniValue::VARR); p.push_back(0); p.push_back(-1); p.push_back(UniValue(UniValue::VOBJ)); p.push_back(tf);
            const UniValue logs = rpc("searchlogs", p, false);
            for (size_t i = 0; i < logs.size(); ++i) {
                const UniValue& lg = logs[i]["log"];
                for (size_t j = 0; j < lg.size(); ++j)
                    if (lg[j]["topics"].size() == 4) cols.insert(lg[j]["address"].get_str());   // NFT transfers have 4 topics
            }
        } catch (...) {}   // event log off: only known collections are shown
    }
    auto call = [this](const std::string& contract, const std::string& data) -> std::string {
        UniValue p(UniValue::VARR); p.push_back(contract); p.push_back(data);
        const UniValue r = rpc("callcontract", p, false);
        if (r["executionResult"]["excepted"].get_str() != "None") return {};
        return r["executionResult"]["output"].get_str();
    };
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("My NFTs"), &v);
    d->setMinimumWidth(820);
    auto* table = new QTableWidget(0, 4);
    table->setHorizontalHeaderLabels({tr("Collection"), tr("Item"), tr("In vault"), tr("Link")});
    table->horizontalHeader()->setStretchLastSection(true);
    table->setSelectionBehavior(QAbstractItemView::SelectRows);
    table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    for (const std::string& c : cols) {
        try {
            const std::string nm = decodeAbiString(call(c, THC_SEL_NAME));
            const std::string ts = call(c, THC_SEL_TOTALSUPPLY);
            if (ts.size() != 64) continue;
            const uint64_t n = std::min<uint64_t>(std::stoull(ts.substr(48), nullptr, 16), 2000);
            for (uint64_t i = 1; i <= n; ++i) {
                const std::string own = call(c, std::string(THC_SEL_OWNEROF) + abiWord(arith_uint256(i)));
                if (own.size() != 64) continue;
                auto it = idToVault.find(own.substr(24));
                if (it == idToVault.end()) continue;
                const std::string uri = decodeAbiString(call(c, std::string(THC_SEL_TOKENURI) + abiWord(arith_uint256(i))));
                const int r = table->rowCount();
                table->insertRow(r);
                auto* first = new QTableWidgetItem(QString::fromStdString(nm.empty() ? c : nm));
                first->setData(Qt::UserRole, QString::fromStdString(c));
                first->setToolTip(tr("Collection address %1").arg(QString::fromStdString(c)));
                table->setItem(r, 0, first);
                table->setItem(r, 1, new QTableWidgetItem("#" + QString::number(i)));
                table->setItem(r, 2, new QTableWidgetItem(QString::fromStdString(it->second)));
                table->setItem(r, 3, new QTableWidgetItem(QString::fromStdString(uri)));
            }
        } catch (...) {}
    }
    v->addWidget(table);
    if (table->rowCount() == 0) v->addWidget(wrapLabel(tr("No NFTs in your vaults yet. NFTs sent to you show here by themselves; you can also add a collection by its address.")));
    v->addWidget(wrapLabel(tr("Pictures are not loaded by the wallet. Open a link only if you trust who made the collection: anyone can copy a famous name, "
                              "so check the collection address."), "dlgWarn"));
    auto* row = new QHBoxLayout;
    auto* open = new QPushButton(tr("Open link"));
    auto* send = new QPushButton(tr("Send to..."));
    auto* add = new QPushButton(tr("Add a collection")); add->setObjectName("ghost");
    row->addWidget(add); row->addStretch(); row->addWidget(open); row->addWidget(send);
    v->addLayout(row);
    connect(open, &QPushButton::clicked, d, [=, this] {
        const int r = table->currentRow(); if (r < 0) return;
        QString l = table->item(r, 3)->text();
        if (l.startsWith("ipfs://")) l = "https://ipfs.io/ipfs/" + l.mid(7);
        if (!l.startsWith("https://")) return;
        if (QMessageBox::question(d, tr("Open link"), tr("Open this page in your browser?\n\n%1\n\nHempCoin does not check what is there.").arg(l)) == QMessageBox::Yes)
            QDesktopServices::openUrl(QUrl(l));
    });
    connect(add, &QPushButton::clicked, d, [=, this] {
        bool ok = false;
        const QString a = QInputDialog::getText(d, tr("Add a collection"), tr("Collection address (40 characters):"), QLineEdit::Normal, QString(), &ok).trimmed().toLower();
        if (!ok || a.size() != 40 || !IsHex(a.toStdString())) return;
        QSettings st; QStringList l = st.value(collectionsKey(walletModel) + "/watched").toStringList();
        if (!l.contains(a)) l << a;
        st.setValue(collectionsKey(walletModel) + "/watched", l);
        d->close(); myNftsDialog();
    });
    connect(send, &QPushButton::clicked, d, [=, this] {
        const int r = table->currentRow(); if (r < 0) return;
        const std::string c = table->item(r, 0)->data(Qt::UserRole).toString().toStdString();
        const uint64_t item = table->item(r, 1)->text().mid(1).toULongLong();
        const std::string from = table->item(r, 2)->text().toStdString();
        bool ok = false;
        const QString dest = QInputDialog::getText(d, tr("Send NFT"), tr("Send item #%1 to (a thc1z vault address or a token and NFT ID):").arg(item), QLineEdit::Normal, QString(), &ok).trimmed();
        if (!ok) return;
        const std::string toid = toContractId(dest.toStdString()), fromid = toContractId(from);
        if (toid.empty()) { QMessageBox::warning(d, tr("Send NFT"), tr("Use a thc1z vault address or a 40 character token and NFT ID.")); return; }
        if (QMessageBox::question(d, tr("Send NFT"), tr("Send item #%1 to %2? This can not be undone.").arg(item).arg(dest)) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        try {
            UniValue p(UniValue::VARR);
            p.push_back(c);
            p.push_back(std::string(THC_SEL_TRANSFERFROM) + abiAddr(fromid) + abiAddr(toid) + abiWord(arith_uint256(item)));
            p.push_back(0); p.push_back(300000); p.push_back(UniValue()); p.push_back(from);
            rpc("sendtocontract", p);
            QMessageBox::information(d, tr("Send NFT"), tr("Sent. It leaves your list after the next block."));
            d->close();
        } catch (...) {
            QMessageBox::warning(d, tr("Send NFT"), tr("Not sent: %1").arg(rpcError(std::current_exception())));
        }
    });
    d->show();
}

void ThcToolsPage::findTokensDialog()
{
    if (!walletModel) return;
    std::set<std::string> have;
    for (const auto& t : walletModel->wallet().getTokens()) have.insert(t.contract_address);
    std::map<std::string, std::string> found;   // contract -> vault that received it
    bool no_log = false;
    try {
        for (const auto& [id, a] : ownVaultIds([this](const std::string& m, const UniValue& p) { return rpc(m, p); })) {
            UniValue topics(UniValue::VARR); topics.push_back(THC_TOPIC_TRANSFER); topics.push_back(UniValue()); topics.push_back(std::string(24, '0') + id);
            UniValue tf(UniValue::VOBJ); tf.pushKV("topics", topics);
            UniValue p(UniValue::VARR); p.push_back(0); p.push_back(-1); p.push_back(UniValue(UniValue::VOBJ)); p.push_back(tf);
            UniValue logs;
            try { logs = rpc("searchlogs", p, false); } catch (...) { if (rpcError(std::current_exception()).contains("indexing disabled")) { no_log = true; break; } continue; }
            for (size_t k = 0; k < logs.size(); ++k) {
                const UniValue& lg = logs[k]["log"];
                for (size_t j = 0; j < lg.size(); ++j)
                    if (lg[j]["topics"].size() == 3 && !have.count(lg[j]["address"].get_str())) found.emplace(lg[j]["address"].get_str(), a);
            }
        }
    } catch (...) {}
    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Find tokens sent to me"), &v);
    if (no_log) {
        v->addWidget(wrapLabel(tr("This wallet does not keep the contract event log, so it can not look for tokens by itself. "
                                  "Add a token by its contract address in QRC Tokens instead.")));
    } else if (found.empty()) {
        v->addWidget(wrapLabel(tr("No new tokens. Every token sent to your vaults is already in your list.")));
    } else {
        v->addWidget(wrapLabel(tr("New tokens, not checked. Anyone can send you a token, including fake copies of real ones. Only add a token you expect."), "dlgWarn"));
        for (const auto& [c, va] : found) {
            UniValue p(UniValue::VARR); p.push_back(c);
            std::string nm = "?", sy = "?"; int dc = 0;
            try { nm = rpc("qrc20name", p, false).get_str(); sy = rpc("qrc20symbol", p, false).get_str(); dc = rpc("qrc20decimals", p, false).getInt<int>(); } catch (...) {}
            auto* row = new QHBoxLayout;
            row->addWidget(wrapLabel(QString::fromStdString(nm + " (" + sy + ")\n" + c)), 1);
            auto* addb = new QPushButton(tr("Add"));
            row->addWidget(addb);
            v->addLayout(row);
            connect(addb, &QPushButton::clicked, d, [=, this] {
                interfaces::TokenInfo ti;
                ti.contract_address = c; ti.token_name = nm; ti.token_symbol = sy; ti.decimals = dc; ti.sender_address = va;
                walletModel->wallet().addTokenEntry(ti);
                addb->setEnabled(false); addb->setText(tr("Added"));
            });
        }
    }
    auto* close = new QPushButton(tr("Close")); close->setObjectName("ghost");
    connect(close, &QPushButton::clicked, d, &QDialog::close);
    v->addWidget(close, 0, Qt::AlignRight);
    d->show();
}

// ---------------------------------------------------------------------------------------------------------------------
// QRC Tokens helpers: marks, payment links, token details, send to many, and tokens added by themselves.

static QString tokenKey(WalletModel* m) { return "thcTokens/" + QString::fromStdString(Params().GetChainTypeString()) + "/" + m->getWalletName(); }

bool ThcTokenUnchecked(WalletModel* model, const QString& contract)
{
    return model && QSettings().value(tokenKey(model) + "/unchecked").toStringList().contains(contract.toLower());
}

void ThcTokenSetChecked(WalletModel* model, const QString& contract)
{
    if (!model) return;
    QSettings st; QStringList l = st.value(tokenKey(model) + "/unchecked").toStringList();
    l.removeAll(contract.toLower());
    st.setValue(tokenKey(model) + "/unchecked", l);
}

void ThcTokenIgnore(WalletModel* model, const QString& contract)
{
    if (!model) return;
    QSettings st; QStringList l = st.value(tokenKey(model) + "/ignored").toStringList();
    if (!l.contains(contract.toLower())) l << contract.toLower();
    st.setValue(tokenKey(model) + "/ignored", l);
    ThcTokenSetChecked(model, contract);
}

QString ThcTokenPaymentLink(const QString& vault, const QString& contract, const QString& amount)
{
    QString link = "thc:" + vault.toUpper() + "?req-token=" + contract.toLower();
    if (!amount.trimmed().isEmpty()) link += "&req-tokenamount=" + amount.trimmed();
    return link;
}

bool ThcParseTokenPaymentLink(const QString& link, QString& vault, QString& contract, QString& amount)
{
    const QString t = link.trimmed();
    if (!t.startsWith("thc:", Qt::CaseInsensitive)) return false;
    const QString body = t.mid(4);
    vault = body.section('?', 0, 0).toLower();
    const QUrlQuery q(body.section('?', 1));
    contract = q.queryItemValue("req-token").toLower();
    amount = q.queryItemValue("req-tokenamount");
    return !vault.isEmpty();
}

namespace {
//! Whole token units -> text with the token's decimals, e.g. 150000000 with 8 decimals -> "1.5".
QString fmtUnits(arith_uint256 v, int decimals)
{
    std::string digits;
    if (v == 0) digits = "0";
    while (v > 0) { const arith_uint256 q = v / 10; digits.insert(digits.begin(), char('0' + (v - q * 10).GetLow64())); v = q; }
    if (decimals > 0) {
        if ((int)digits.size() <= decimals) digits.insert(0, decimals - digits.size() + 1, '0');
        digits.insert(digits.size() - decimals, ".");
        while (digits.back() == '0') digits.pop_back();
        if (digits.back() == '.') digits.pop_back();
    }
    QString out = QString::fromStdString(digits);
    const int dot = out.indexOf('.') < 0 ? out.size() : out.indexOf('.');
    for (int i = dot - 3; i > 0; i -= 3) out.insert(i, ',');
    return out;
}

arith_uint256 abiToArith(const std::string& hex)
{
    if (hex.size() < 64) return arith_uint256();
    const auto u = uint256::FromHex(hex.substr(0, 64));
    return u ? UintToArith256(*u) : arith_uint256();
}
} // namespace

void ThcToolsPage::tokenDetails(const QString& contractQ, const QString& vaultQ)
{
    if (!walletModel) return;
    const std::string c = contractQ.toLower().toStdString();
    auto call = [this, &c](const std::string& data) -> std::string {
        UniValue p(UniValue::VARR); p.push_back(c); p.push_back(data);
        const UniValue r = rpc("callcontract", p, false);
        if (r["executionResult"]["excepted"].get_str() != "None") return {};
        return r["executionResult"]["output"].get_str();
    };
    std::string name = "?", symbol = "?";
    int decimals = 0;
    arith_uint256 supply, mine;
    try { name = decodeAbiString(call(THC_SEL_NAME)); } catch (...) {}
    try { symbol = decodeAbiString(call(THC_SEL_SYMBOL)); } catch (...) {}
    try { decimals = (int)abiToArith(call("313ce567")).GetLow64(); } catch (...) {}
    try { supply = abiToArith(call(THC_SEL_TOTALSUPPLY)); } catch (...) {}
    const std::string vid = toContractId(vaultQ.toStdString());
    try { if (!vid.empty()) mine = abiToArith(call("70a08231" + abiAddr(vid))); } catch (...) {}

    // Made from the HempCoin fixed supply template? The live contract code is part of the template's creation code.
    QString kind = tr("Unknown");
    bool fixed = false;
    try {
        UniValue p(UniValue::VARR); p.push_back(c);
        const UniValue a = rpc("getaccountinfo", p, false);
        const std::string code = ToLower(a["code"].get_str());
        // Fixed values (immutables) are written into the live code where the template has zero placeholders.
        const std::string t(THC_TOKEN_CODE);
        const size_t at = code.size() > 200 ? t.find(code.substr(0, 64)) : std::string::npos;
        if (at != std::string::npos && at + code.size() <= t.size()) {
            size_t diffs = 0; fixed = true;
            for (size_t k = 0; k < code.size() && fixed; ++k)
                if (code[k] != t[at + k]) { if (t[at + k] != '0') fixed = false; else ++diffs; }
            if (diffs > 256) fixed = false;
        }
        kind = fixed ? tr("Made from the HempCoin fixed supply template: nobody, its maker included, can make more, freeze anyone or change the rules.")
                     : tr("Not the HempCoin template. This contract can have its own rules (for example making more or blocking transfers). Check who made it before you trust it.");
    } catch (...) {}

    // Who made it and when: the first transfer from the zero address.
    QString made = tr("Unknown (this wallet does not keep the event log)");
    try {
        UniValue addrs(UniValue::VARR); addrs.push_back(c);
        UniValue af(UniValue::VOBJ); af.pushKV("addresses", addrs);
        UniValue topics(UniValue::VARR); topics.push_back(THC_TOPIC_TRANSFER); topics.push_back(std::string(64, '0'));
        UniValue tf(UniValue::VOBJ); tf.pushKV("topics", topics);
        UniValue p(UniValue::VARR); p.push_back(0); p.push_back(-1); p.push_back(af); p.push_back(tf);
        const UniValue logs = rpc("searchlogs", p, false);
        made = tr("Not found");
        if (logs.size() > 0) {
            const UniValue& first = logs[0];
            std::string to;
            for (size_t j = 0; j < first["log"].size(); ++j)
                if (first["log"][j]["topics"].size() == 3) { to = first["log"][j]["topics"][2].get_str().substr(24); break; }
            const auto own = ownVaultIds([this](const std::string& m, const UniValue& q) { return rpc(m, q); });
            const auto it = own.find(to);
            made = tr("Block %1, by %2").arg(first["blockNumber"].getInt<int>())
                       .arg(it != own.end() ? tr("your vault %1").arg(QString::fromStdString(it->second)) : tr("token and NFT ID %1").arg(QString::fromStdString(to)));
        }
    } catch (...) {}

    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Token details"), &v);
    d->setMinimumWidth(720);
    auto* grid = new QGridLayout;
    int r = 0;
    auto row = [&](const QString& k, const QString& val) {
        auto* kl = new QLabel(k);
        auto* vl = wrapLabel(val);
        vl->setTextInteractionFlags(Qt::TextSelectableByMouse);
        grid->addWidget(kl, r, 0, Qt::AlignTop); grid->addWidget(vl, r, 1); ++r;
    };
    row(tr("Name"), QString::fromStdString(name));
    row(tr("Symbol"), QString::fromStdString(symbol));
    row(tr("Decimal places"), QString::number(decimals));
    row(tr("Total supply"), fmtUnits(supply, decimals) + " " + QString::fromStdString(symbol));
    row(tr("In your vault"), fmtUnits(mine, decimals) + " " + QString::fromStdString(symbol) + "\n" + vaultQ);
    row(tr("Contract address"), QString::fromStdString(c));
    row(tr("Made"), made);
    row(tr("Rules"), kind);
    v->addLayout(grid);
    const bool unchecked = ThcTokenUnchecked(walletModel, contractQ);
    if (unchecked)
        v->addWidget(wrapLabel(tr("This token was added by itself because someone sent it to your vault. Anyone can make a token with a famous name; "
                                  "compare the contract address with the one the real project publishes."), "dlgWarn"));
    else if (!fixed)
        v->addWidget(wrapLabel(tr("Tokens made by other people are not checked or backed by HempCoin."), "dlgWarn"));
    auto* btns = new QHBoxLayout;
    auto* copy = new QPushButton(tr("Copy contract address")); copy->setObjectName("ghost");
    auto* many = new QPushButton(tr("Send to many"));
    btns->addWidget(copy);
    if (unchecked) {
        auto* ok = new QPushButton(tr("I know this token")); ok->setObjectName("ghost");
        btns->addWidget(ok);
        connect(ok, &QPushButton::clicked, d, [=, this] {
            if (QMessageBox::question(d, tr("Token details"), tr("Mark %1 as checked? Only do this if the contract address matches the one the project publishes.")
                    .arg(QString::fromStdString(symbol))) != QMessageBox::Yes) return;
            ThcTokenSetChecked(walletModel, contractQ);
            if (walletModel->getTokenItemModel()) Q_EMIT walletModel->getTokenItemModel()->layoutChanged();
            ok->setEnabled(false); ok->setText(tr("Checked"));
        });
    }
    btns->addStretch();
    btns->addWidget(many);
    auto* close = new QPushButton(tr("Close")); close->setObjectName("ghost");
    btns->addWidget(close);
    v->addLayout(btns);
    connect(copy, &QPushButton::clicked, d, [=] { GUIUtil::setClipboard(QString::fromStdString(c)); });
    connect(many, &QPushButton::clicked, d, [=, this] { d->close(); sendTokenToMany(contractQ, vaultQ); });
    connect(close, &QPushButton::clicked, d, &QDialog::close);
    d->show();
}

void ThcToolsPage::sendTokenToMany(const QString& contractQ, const QString& vaultQ)
{
    if (!walletModel) return;
    static constexpr int GAS_LIMIT = 250000;          // unused gas comes back
    static constexpr double GAS_THC = 0.1;            // GAS_LIMIT x 0.0000004 THC
    static constexpr double FEE_THC = 0.02;           // a 3.7 KB vault input at the minimum fee rate, rounded up
    static constexpr int PER_BLOCK = 20;              // the memory pool holds at most 25 unconfirmed payments in a row
    static constexpr int MAX_LINES = 1000;

    struct Line { int no; QString text; std::string id; arith_uint256 amount; bool sent{false}; };
    struct State {
        std::vector<Line> lines; size_t next{0}; int sentThisRound{0}; bool waited{false}; bool running{false};
        int waitHeight{-1}; std::string contract, vault; int decimals{0}; QString symbol;
    };
    auto S = std::make_shared<State>();

    QVBoxLayout* v;
    QDialog* d = makeDialog(this, tr("Send a Token to Many"), &v);
    d->setMinimumWidth(760);
    v->addWidget(wrapLabel(tr("Hand out a token to a list of vaults. Paste one line per vault: the vault address (or its token and NFT ID), "
                              "a comma, then the amount. Nothing is sent until you check the list and press Send.")));
    auto* tokenBox = new QComboBox;
    for (const auto& t : walletModel->wallet().getTokens()) {
        const QString label = QString::fromStdString(t.token_name + " (" + t.token_symbol + ")  in  " + t.sender_address);
        tokenBox->addItem(label, QStringList{QString::fromStdString(t.contract_address), QString::fromStdString(t.sender_address),
                                             QString::number(t.decimals), QString::fromStdString(t.token_symbol)});
        if (QString::fromStdString(t.contract_address) == contractQ.toLower() && QString::fromStdString(t.sender_address) == vaultQ)
            tokenBox->setCurrentIndex(tokenBox->count() - 1);
    }
    auto* tr1 = new QHBoxLayout; tr1->addWidget(new QLabel(tr("Token"))); tr1->addWidget(tokenBox, 1); v->addLayout(tr1);
    auto* edit = new QPlainTextEdit;
    edit->setPlaceholderText(tr("thc1z...first vault..., 250\nthc1z...second vault..., 1000.5"));
    edit->setMinimumHeight(220);
    v->addWidget(edit);
    auto* status = wrapLabel(QString());
    v->addWidget(status);
    auto* btns = new QHBoxLayout;
    auto* load = new QPushButton(tr("Load a file")); load->setObjectName("ghost");
    auto* check = new QPushButton(tr("Check the list"));
    auto* copyLeft = new QPushButton(tr("Copy the lines not sent")); copyLeft->setObjectName("ghost"); copyLeft->setVisible(false);
    auto* send = new QPushButton(tr("Send")); send->setEnabled(false);
    btns->addWidget(load); btns->addWidget(copyLeft); btns->addStretch(); btns->addWidget(check); btns->addWidget(send);
    v->addLayout(btns);
    v->addWidget(wrapLabel(tr("Each vault is a separate payment. At most %1 go out per block, so a long list takes a few minutes. Keep this window open "
                              "until it says done.").arg(PER_BLOCK)));
    auto* timer = new QTimer(d);
    timer->setInterval(4000);

    connect(load, &QPushButton::clicked, d, [=] {
        const QString f = QFileDialog::getOpenFileName(d, tr("Load a list"), QString(), tr("Lists (*.csv *.txt);;All files (*)"));
        if (f.isEmpty()) return;
        QFile file(f);
        if (!file.open(QIODevice::ReadOnly | QIODevice::Text) || file.size() > 2000000) { status->setText(tr("Could not read that file.")); return; }
        edit->setPlainText(QString::fromUtf8(file.readAll()));
        send->setEnabled(false);
    });
    connect(edit, &QPlainTextEdit::textChanged, d, [=] { if (!S->running) send->setEnabled(false); });
    connect(tokenBox, qOverload<int>(&QComboBox::currentIndexChanged), d, [=] { if (!S->running) send->setEnabled(false); });

    auto rpcf = [this](const std::string& m, const UniValue& p) { return rpc(m, p); };

    connect(check, &QPushButton::clicked, d, [=, this] {
        send->setEnabled(false);
        if (tokenBox->count() == 0) { status->setText(tr("There are no tokens in your list. Add or create one first.")); return; }
        const QStringList td = tokenBox->currentData().toStringList();
        S->contract = td[0].toStdString(); S->vault = td[1].toStdString(); S->decimals = td[2].toInt(); S->symbol = td[3];
        S->lines.clear(); S->next = 0;
        if (toContractId(S->vault).empty()) { status->setText(tr("This token is held by an old style address. Move it into a vault first.")); return; }
        QStringList errors;
        std::set<std::string> seen;
        arith_uint256 total;
        const QStringList raw = edit->toPlainText().split('\n');
        int no = 0;
        for (QString ln : raw) {
            ++no;
            ln = ln.trimmed();
            if (ln.isEmpty() || ln.startsWith('#')) continue;
            if (S->lines.size() >= (size_t)MAX_LINES) { errors << tr("At most %1 vaults in one list.").arg(MAX_LINES); break; }
            const QStringList parts = ln.split(QRegularExpression("[,;\\t ]+"), Qt::SkipEmptyParts);
            if (parts.size() != 2) { errors << tr("Line %1: put a vault address, a comma and an amount.").arg(no); continue; }
            Line L; L.no = no; L.text = ln;
            L.id = toContractId(parts[0].trimmed().toStdString());
            if (L.id.empty()) { errors << tr("Line %1: %2 is not a vault address (thc1z...) or a token and NFT ID.").arg(no).arg(parts[0]); continue; }
            if (!parseAmount(parts[1], S->decimals, L.amount)) { errors << tr("Line %1: %2 is not an amount above 0 with at most %3 decimal places.").arg(no).arg(parts[1]).arg(S->decimals); continue; }
            if (!seen.insert(L.id).second) { errors << tr("Line %1: this vault is already in the list.").arg(no); continue; }
            total += L.amount;
            S->lines.push_back(L);
        }
        if (errors.isEmpty() && S->lines.empty()) errors << tr("The list is empty.");
        arith_uint256 have;
        double thc = 0;
        try {
            UniValue p(UniValue::VARR); p.push_back(S->contract); p.push_back("70a08231" + abiAddr(toContractId(S->vault)));
            const UniValue r = rpc("callcontract", p, false);
            have = abiToArith(r["executionResult"]["output"].get_str());
            UniValue u(UniValue::VARR); u.push_back(0); u.push_back(9999999); UniValue as(UniValue::VARR); as.push_back(S->vault); u.push_back(as);
            const UniValue us = rpcf("listunspent", u);
            for (size_t i = 0; i < us.size(); ++i) if (us[i]["spendable"].get_bool()) thc += us[i]["amount"].get_real();
        } catch (...) {}
        const double need = S->lines.size() * (GAS_THC + FEE_THC);
        if (errors.isEmpty() && total > have)
            errors << tr("The list adds up to %1 %2 but the vault holds %3 %2.").arg(fmtUnits(total, S->decimals), S->symbol, fmtUnits(have, S->decimals));
        if (errors.isEmpty() && thc < need)
            errors << tr("Fees: the vault needs about %1 THC for %2 payments and holds %3 THC. Send some THC to %4 first.")
                          .arg(fmtThc(need)).arg(S->lines.size()).arg(fmtThc(thc)).arg(QString::fromStdString(S->vault));
        if (!errors.isEmpty()) {
            status->setObjectName("dlgWarn"); status->style()->unpolish(status); status->style()->polish(status);
            status->setText(errors.mid(0, 8).join("\n") + (errors.size() > 8 ? "\n" + tr("and %1 more.").arg(errors.size() - 8) : QString()));
            return;
        }
        status->setObjectName(""); status->style()->unpolish(status); status->style()->polish(status);
        status->setText(tr("Ready: %1 %2 to %3 vaults. Fee about %4 THC in total, paid from the vault; unused gas comes back.")
                            .arg(fmtUnits(total, S->decimals), S->symbol).arg(S->lines.size()).arg(fmtThc(S->lines.size() * 0.05)));
        send->setEnabled(true);
    });

    auto left = [S]() { int n = 0; for (const auto& l : S->lines) if (!l.sent) ++n; return n; };
    auto finish = [=](const QString& msg) {
        S->running = false; timer->stop();
        edit->setReadOnly(false); tokenBox->setEnabled(true); check->setEnabled(true);
        status->setText(msg);
        copyLeft->setVisible(left() > 0);
    };
    // Send what fits in this block; then wait for the next block and go on.
    auto pump = std::make_shared<std::function<void()>>();
    *pump = [=, this] {
        while (S->next < S->lines.size() && S->sentThisRound < PER_BLOCK) {
            Line& L = S->lines[S->next];
            try {
                UniValue p(UniValue::VARR);
                p.push_back(S->contract);
                p.push_back("a9059cbb" + abiAddr(L.id) + abiWord(L.amount));
                p.push_back(0); p.push_back(GAS_LIMIT); p.push_back(UniValue()); p.push_back(S->vault);
                rpc("sendtocontract", p);
                L.sent = true; ++S->next; ++S->sentThisRound; S->waited = false;
            } catch (...) {
                const QString err = rpcError(std::current_exception());
                if (S->sentThisRound == 0 && S->waited) {
                    finish(tr("Stopped at line %1: %2\n%3 sent, %4 not sent.").arg(L.no).arg(err).arg((int)S->lines.size() - left()).arg(left()));
                    return;
                }
                S->sentThisRound = PER_BLOCK;   // wait for the next block, then try this line again
                S->waited = true;
            }
        }
        const int done = (int)S->lines.size() - left();
        if (S->next >= S->lines.size()) {
            finish(tr("Done: sent to all %1 vaults. The tokens arrive with the next blocks.").arg(done));
            send->setEnabled(false);
            return;
        }
        try { S->waitHeight = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>(); } catch (...) {}
        status->setText(tr("Sent %1 of %2. Waiting for the next block to send the rest (about 32 seconds)...").arg(done).arg(S->lines.size()));
        timer->start();
    };
    connect(timer, &QTimer::timeout, d, [=, this] {
        int h = -1;
        try { h = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>(); } catch (...) {}
        if (h > S->waitHeight) { timer->stop(); S->sentThisRound = 0; (*pump)(); }
    });
    connect(send, &QPushButton::clicked, d, [=, this] {
        if (S->lines.empty() || S->running) return;
        arith_uint256 total; for (const auto& l : S->lines) if (!l.sent) total += l.amount;
        if (QMessageBox::question(d, tr("Send a Token to Many"), tr("Send %1 %2 to %3 vaults from %4?\n\nThis can not be undone.")
                .arg(fmtUnits(total, S->decimals), S->symbol).arg(left()).arg(QString::fromStdString(S->vault))) != QMessageBox::Yes) return;
        WalletModel::UnlockContext ctx(walletModel->requestUnlock());
        if (!ctx.isValid()) return;
        S->running = true; S->sentThisRound = 0; S->waited = false;
        edit->setReadOnly(true); tokenBox->setEnabled(false); check->setEnabled(false); send->setEnabled(false); copyLeft->setVisible(false);
        (*pump)();
    });
    connect(copyLeft, &QPushButton::clicked, d, [=] {
        QStringList out; for (const auto& l : S->lines) if (!l.sent) out << l.text;
        GUIUtil::setClipboard(out.join("\n"));
    });
    d->setAttribute(Qt::WA_DeleteOnClose);
    connect(d, &QDialog::rejected, d, [=] {
        if (S->running && left() > 0)
            QMessageBox::information(this, tr("Send a Token to Many"), tr("Stopped. %1 of %2 vaults were not sent to. Open Send to many again and paste the rest.")
                                         .arg(left()).arg(S->lines.size()));
        S->running = false; timer->stop();
    });
    d->show();
}

int ThcToolsPage::autoAddTokens()
{
    if (!walletModel || tokenScanOff || walletModel->node().shutdownRequested()) return 0;
    const QString key = tokenKey(walletModel);
    QSettings st;
    const auto ids = ownVaultIds([this](const std::string& m, const UniValue& p) { return rpc(m, p); });
    if (ids.empty()) return 0;
    int tip = 0;
    try { tip = rpc("getblockcount", UniValue(UniValue::VARR), false).getInt<int>(); } catch (...) { return 0; }
    if (tip < 1) return 0;   // before launch there is nothing to look at (and a search of block 0 alone is refused)
    int from = st.value(key + "/scanHeight", 0).toInt();
    from = (int)ids.size() != st.value(key + "/scanVaults", 0).toInt() ? 0 : std::max(0, from - 10);
    const QStringList ignored = st.value(key + "/ignored").toStringList();
    std::map<std::pair<std::string, std::string>, std::set<std::string>> found;   // (contract, receiving vault) -> transactions
    for (const auto& [id, va] : ids) {
        UniValue topics(UniValue::VARR); topics.push_back(THC_TOPIC_TRANSFER); topics.push_back(UniValue()); topics.push_back(std::string(24, '0') + id);
        UniValue tf(UniValue::VOBJ); tf.pushKV("topics", topics);
        UniValue p(UniValue::VARR); p.push_back(from); p.push_back(tip); p.push_back(UniValue(UniValue::VOBJ)); p.push_back(tf);
        UniValue logs;
        try { logs = rpc("searchlogs", p, false); } catch (...) {
            // Stop for this session only when the node keeps no event log; any other error is tried again next minute.
            if (rpcError(std::current_exception()).contains("indexing disabled")) tokenScanOff = true;
            return 0;
        }
        for (size_t i = 0; i < logs.size(); ++i) {
            const UniValue& lg = logs[i]["log"];
            for (size_t j = 0; j < lg.size(); ++j) {
                if (lg[j]["topics"].size() != 3 || lg[j]["topics"][0].get_str() != THC_TOPIC_TRANSFER) continue;   // NFT transfers have 4 topics
                if (lg[j]["topics"][2].get_str().substr(24) != id) continue;
                auto& f = found[{lg[j]["address"].get_str(), va}];
                if (logs[i]["transactionHash"].isStr()) f.insert(logs[i]["transactionHash"].get_str());
            }
        }
    }
    int added = 0;
    QStringList unchecked = st.value(key + "/unchecked").toStringList();
    for (const auto& [key, txids] : found) {
        const std::string& c = key.first;
        const std::string& va = key.second;
        if (ignored.contains(QString::fromStdString(c))) continue;
        interfaces::TokenInfo ti;
        ti.contract_address = c; ti.sender_address = va;
        bool listed = false, knownElsewhere = false;
        for (const auto& t : walletModel->wallet().getTokens()) {
            if (t.contract_address != c) continue;
            if (t.sender_address == va) { listed = true; break; }
            knownElsewhere = true;   // already in the list for another vault of this wallet
        }
        if (listed) continue;
        try {
            UniValue p(UniValue::VARR); p.push_back(c);
            ti.token_name = rpc("qrc20name", p, false).get_str();
            ti.token_symbol = rpc("qrc20symbol", p, false).get_str();
            ti.decimals = rpc("qrc20decimals", p, false).getInt<int>();
            UniValue b(UniValue::VARR); b.push_back(c); b.push_back(va);
            const std::string bal = rpc("qrc20balanceof", b, false).get_str();
            if (bal.find_first_not_of("0.") == std::string::npos) continue;   // nothing left in that vault
        } catch (...) { continue; }   // not a token
        if (ti.token_name.empty() || ti.token_symbol.empty() || ti.token_name.size() > 64 || ti.token_symbol.size() > 12) continue;
        // Did this wallet pay for a transaction that brought the token (it made the token or moved it between its own vaults)?
        bool ours = knownElsewhere && !unchecked.contains(QString::fromStdString(c));
        for (const std::string& txid : txids) {
            try {
                UniValue g(UniValue::VARR); g.push_back(txid);
                if (rpc("gettransaction", g).exists("fee")) { ours = true; break; }
            } catch (...) {}
        }
        walletModel->wallet().addTokenEntry(ti);
        if (!ours && !unchecked.contains(QString::fromStdString(c))) unchecked << QString::fromStdString(c);
        ++added;
    }
    st.setValue(key + "/unchecked", unchecked);
    st.setValue(key + "/scanHeight", tip);
    st.setValue(key + "/scanVaults", (int)ids.size());
    return added;
}
