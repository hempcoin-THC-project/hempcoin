#include <qt/stakepage.h>
#include <qt/forms/ui_stakepage.h>

#include <qt/bitcoinunits.h>
#include <qt/guiconstants.h>
#include <qt/guiutil.h>
#include <qt/optionsmodel.h>
#include <qt/platformstyle.h>
#include <qt/transactionfilterproxy.h>
#include <qt/transactionrecord.h>
#include <qt/transactiontablemodel.h>
#include <qt/walletmodel.h>
#include <interfaces/wallet.h>
#include <interfaces/node.h>
#include <qt/transactiondescdialog.h>
#include <qt/styleSheet.h>
#include <qt/transactionview.h>
#include <qt/hardwaresigntx.h>
#include <consensus/amount.h>

#include <node/miner.h>

#include <QSortFilterProxyModel>
#include <QTimer>
#include <QUrl>
#include <univalue.h>

Q_DECLARE_METATYPE(interfaces::WalletBalances)

StakePage::StakePage(const PlatformStyle *_platformStyle, QWidget *parent) :
    QWidget(parent),
    ui(new Ui::StakePage),
    clientModel(nullptr),
    walletModel(nullptr),
    platformStyle(_platformStyle),
    transactionView(0),
    m_subsidy(0),
    m_networkWeight(0),
    m_expectedAnnualROI(0)
{
    ui->setupUi(this);
    ui->checkStake->setEnabled(true); // THC: vault staking works even when the old staker is turned off (-staking=0)
    transactionView = new TransactionView(platformStyle, this, true);
    ui->frameStakeRecords->layout()->addWidget(transactionView);
}

StakePage::~StakePage()
{
    delete ui;
}

void StakePage::setClientModel(ClientModel *_clientModel)
{
    this->clientModel = _clientModel;

    if (_clientModel) {
        connect(_clientModel, &ClientModel::numBlocksChanged, this, &StakePage::numBlocksChanged);
        int height = _clientModel->node().getNumBlocks();
        ui->labelHeight->setText(QString::number(height));
        m_subsidy = _clientModel->node().getBlockSubsidy(height);
        m_networkWeight = _clientModel->node().getNetworkStakeWeight();
        m_expectedAnnualROI = _clientModel->node().getEstimatedAnnualROI();
        updateNetworkWeight();
        updateAnnualROI();
    }
}

void StakePage::setWalletModel(WalletModel *model)
{
    this->walletModel = model;
    if(model && model->getOptionsModel())
    {
        transactionView->setModel(model);
        transactionView->chooseTypeFilter(TransactionFilterProxy::TYPE(TransactionRecord::Generated)); // stake rewards only
        if(model->wallet().privateKeysDisabled()) {
            ui->checkStake->setEnabled(node::ENABLE_HARDWARE_STAKE);
        }
        if(ui->checkStake->isEnabled()) {
            ui->checkStake->setChecked(model->wallet().getEnabledStaking());
        }

        // Keep up to date with wallet
        interfaces::Wallet& wallet = model->wallet();
        interfaces::WalletBalances balances = wallet.getBalances();
        setBalance(balances);
        connect(model, &WalletModel::balanceChanged, this, &StakePage::setBalance);
        auto* sync = new QTimer(this);
        connect(sync, &QTimer::timeout, this, &StakePage::syncStakeSwitch);
        sync->start(3000);
        ui->labelStakeText->setToolTip(tr("Coins that just won a block. They rest for the maturity period before they can stake or be sent again."));
        QTimer::singleShot(500, this, &StakePage::syncStakeSwitch);

        connect(model->getOptionsModel(), &OptionsModel::displayUnitChanged, this, &StakePage::updateDisplayUnit);
    }

    // update the display unit, to not use the default ("BTC")
    updateDisplayUnit();
}

void StakePage::setBalance(const interfaces::WalletBalances& balances)
{
    BitcoinUnit unit = walletModel->getOptionsModel()->getDisplayUnit();
    m_balances = balances;
    CAmount balance = balances.balance;
    CAmount stake = balances.stake;
    ui->labelAssets->setText(BitcoinUnits::formatWithUnit(unit, balance, false, BitcoinUnits::SeparatorStyle::ALWAYS));
    ui->labelStake->setText(BitcoinUnits::formatWithUnit(unit, stake, false, BitcoinUnits::SeparatorStyle::ALWAYS));
}

// THC: vault coins stake through the vault staker. This switch and THC Tools' Start/Stop Staking are the same switch.
static UniValue StakeRpc(WalletModel* m, const std::string& method, const UniValue& params, bool wallet = true)
{
    std::string uri;
    if (wallet) {
        QByteArray enc = QUrl::toPercentEncoding(m->getWalletName());
        uri = "/wallet/" + std::string(enc.constData(), enc.length());
    }
    return m->node().executeRpc(method, params, uri);
}

void StakePage::syncStakeSwitch()
{
    if (!walletModel || walletModel->node().shutdownRequested() || !ui->checkStake->isEnabled()) return;
    bool vault = false;
    try { vault = StakeRpc(walletModel, "getvaultstakinginfo", UniValue(UniValue::VARR), false)["running"].get_bool(); } catch (...) {}
    const bool on = vault || walletModel->wallet().getEnabledStaking();
    if (ui->checkStake->isChecked() != on) ui->checkStake->setChecked(on);
    ui->checkStake->setToolTip(vault ? tr("Staking your vault coins") : on ? tr("Staking ordinary coins") : tr("Staking is off"));
}

void StakePage::on_checkStake_clicked(bool checked)
{
    if(!walletModel)
        return;

    if (!walletModel->wallet().privateKeysDisabled()) {
        if (checked) {
            WalletModel::UnlockContext ctx(walletModel->requestUnlock());
            if (ctx.isValid()) {
                try {
                    UniValue sp(UniValue::VARR);
                    sp.push_back(true);
                    const UniValue seeds = StakeRpc(walletModel, "getvaultstakingseeds", sp);
                    if (!seeds.empty()) {
                        UniValue p(UniValue::VARR);
                        p.push_back(seeds);
                        StakeRpc(walletModel, "startvaultstaking", p, false);
                    }
                } catch (...) {
                }
            }
        } else {
            try { StakeRpc(walletModel, "stopvaultstaking", UniValue(UniValue::VARR), false); } catch (...) {}
        }
        walletModel->wallet().setEnabledStaking(checked);
        QTimer::singleShot(300, this, &StakePage::syncStakeSwitch);
        return;
    }

    bool privateKeysDisabled = walletModel->wallet().privateKeysDisabled();
    if(!privateKeysDisabled)
        walletModel->wallet().setEnabledStaking(checked);

    if(checked && WalletModel::Locked == walletModel->getEncryptionStatus())
        Q_EMIT requireUnlock(true);

    if(privateKeysDisabled)
    {
        if(checked)
        {
            QTimer::singleShot(500, this, &StakePage::askDeviceForStake);
        }
        else
        {
            walletModel->wallet().setEnabledStaking(false);
        }
    }
}

void StakePage::updateDisplayUnit()
{
    if(walletModel && walletModel->getOptionsModel())
    {
        if (m_balances.balance != -1) {
            setBalance(m_balances);
        }
        updateSubsidy();
    }
}

void StakePage::numBlocksChanged(int count, const QDateTime& blockDate, double nVerificationProgress, SyncType header, SynchronizationState sync_state)
{
    if(header==SyncType::BLOCK_SYNC && clientModel && walletModel)
    {
        ui->labelHeight->setText(BitcoinUnits::formatInt(count));
        m_subsidy = clientModel->node().getBlockSubsidy(count);
        m_networkWeight = clientModel->node().getNetworkStakeWeight();
        m_expectedAnnualROI = clientModel->node().getEstimatedAnnualROI();
        updateSubsidy();
        updateNetworkWeight();
        updateAnnualROI();
    }
}

void StakePage::updateSubsidy()
{
    BitcoinUnit unit = walletModel->getOptionsModel()->getDisplayUnit();
    QString strSubsidy = BitcoinUnits::formatWithUnit(unit, m_subsidy, false, BitcoinUnits::SeparatorStyle::ALWAYS) + "/Block";
    ui->labelReward->setText(strSubsidy);
}

void StakePage::updateNetworkWeight()
{
    ui->labelWeight->setText(BitcoinUnits::formatInt(m_networkWeight / COIN));
}

void StakePage::updateAnnualROI()
{
    ui->labelROI->setText(QString::number(m_expectedAnnualROI, 'f', 2) + "%");
}

void StakePage::updateEncryptionStatus()
{
    if(!walletModel)
        return;
    // THC: vault staking keeps running after the wallet locks, so the switch stays on.
    try {
        if (StakeRpc(walletModel, "getvaultstakinginfo", UniValue(UniValue::VARR), false)["running"].get_bool()) { syncStakeSwitch(); return; }
    } catch (...) {}

    int status = walletModel->getEncryptionStatus();
    switch(status)
    {
    case WalletModel::Unlocked:
        if(walletModel->wallet().getEnabledStaking())
        {
            bool checked = ui->checkStake->isChecked();
            if(!checked) ui->checkStake->onStatusChanged();
        }
        break;
    case WalletModel::Locked:
        if(!walletModel->getWalletUnlockStakingOnly())
        {
            bool checked = ui->checkStake->isChecked();
            if(checked) ui->checkStake->onStatusChanged();
        }
        break;
    }
}

void StakePage::askDeviceForStake()
{
    // Get staking device
    HardwareSignTx hardware(this);
    hardware.setModel(walletModel);
    bool staking = hardware.askDevice(true);
    walletModel->wallet().setEnabledStaking(staking);

    // Update stake button
    bool checked = ui->checkStake->isChecked();
    if(checked != staking) ui->checkStake->onStatusChanged();
}
