// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#ifndef BITCOIN_QT_THCTOOLSPAGE_H
#define BITCOIN_QT_THCTOOLSPAGE_H

#include <QPointer>
#include <QWidget>

#include <string>

class ClientModel;
class PlatformStyle;
class WalletModel;
class QLabel;
class QPushButton;
class QCheckBox;
#include <functional>
#include <string>

class QTimer;
class QDialog;
class QGridLayout;
class UniValue;

/** HempCoin tools: big stat cards and one click buttons for the things holders do most. */
class ThcToolsPage : public QWidget
{
    Q_OBJECT

public:
    explicit ThcToolsPage(const PlatformStyle* platformStyle, QWidget* parent = nullptr);
    void setWalletModel(WalletModel* model);
    void setClientModel(ClientModel* model);
    //! QRC Tokens helpers: token details, send a token to many vaults, and add tokens sent to your vaults by themselves.
    void tokenDetails(const QString& contract, const QString& vault);
    void sendTokenToMany(const QString& contract, const QString& vault);
    //! Looks for tokens sent to any vault of this wallet and adds them, marked not checked. Returns how many were added.
    int autoAddTokens();

Q_SIGNALS:
    void backupWallet();
    void encryptWallet();
    void signMessage();
    void verifyMessage();
    void gotoSend();
    void gotoReceive();
    void gotoStake();

public Q_SLOTS:
    void refresh();

private Q_SLOTS:
    void protectCoins();
    void combineVaultCoins();
    void restoreFromWords();
    void toggleStaking();
    void vaultHelp();
    void hashVault();
    //! Tokens and NFTs made easy: create a token, create an NFT collection, mint, see and send your NFTs, find tokens sent to you.
    void tokensHub();
    void createTokenDialog();
    void createCollectionDialog();
    void mintNftDialog();
    void myNftsDialog();
    void findTokensDialog();
    void sendToManyPick() { sendTokenToMany(QString(), QString()); }
    void thcNames();
    void importOldKeys();
    void quantumVault();
    void jackpots();
    void networkVote();
    void myStaking();
    void openUrl(const QString& url);
    void messages();
    void paymentLink();
    void signIn();
    void notarize();
    void guardedVault(int tab = 0);
    void approvals() { guardedVault(2); }
    void scamShield();
    void agentPayments();
    void sendToBase();
    void officialBase();
    void buyGuide();

private:
    UniValue rpc(const std::string& method, const UniValue& params, bool wallet = true);
    QString rpcError(const std::exception_ptr& e) const;
    QWidget* statCard(const QString& title, QLabel** value, QLabel** sub, const QString& accent);
    void addTile(QGridLayout* grid, int index, const QString& title, const QString& text, const char* slot);
    void addTileSignal(QGridLayout* grid, int index, const QString& title, const QString& text, void (ThcToolsPage::*sig)());
    //! Run an RPC call off the GUI thread (proof of work takes seconds) and hand the result back on it.
    void rpcAsync(QWidget* owner, std::string method, UniValue params, std::function<void(const UniValue&, const QString&)> done);

    QPointer<WalletModel> walletModel;   // clears itself when the wallet is closed
    ClientModel* clientModel{nullptr};
    QTimer* timer{nullptr};
    QLabel* balanceValue{nullptr};
    QLabel* balanceSub{nullptr};
    QLabel* stakeValue{nullptr};
    QLabel* stakeSub{nullptr};
    QLabel* heightValue{nullptr};
    QLabel* heightSub{nullptr};
    QLabel* vaultValue{nullptr};
    QLabel* vaultSub{nullptr};
    QLabel* stepVault{nullptr};
    QLabel* stepStake{nullptr};
    QPushButton* protectBtn{nullptr};
    QPushButton* vaultSendBtn{nullptr};
    QPushButton* stakeBtn{nullptr};
    QCheckBox* autoStakeBox{nullptr};
    bool autoStakeTried{false};
    qint64 autoRenewLast{0};         // last auto renew check (wallets left open for months still renew)
    bool autoRenewDeclined{false};   // asked for the password once this session and the holder said no
    //! THC names: renew this wallet's names that have under 60 days left, if auto renew is on for them.
    void autoRenewNames();
    //! After the freeze: move frozen old style coins into vaults in two steps (commit, then reveal about a day later).
    void rescueFrozenCoins();
    //! Ask once per session when a rescue's step 2 is ready.
    void checkRescueReady();
    bool rescueAsked{false};
    bool vaultStakingOn{false};
    //! Start or stop staking this wallet's vault coins. Returns an error text, empty on success.
    QString startVaultStaking();
    void refreshStakingKeys();
    //! Move the given coins to addr with sendall, at most batch coins per transaction. Returns an error text, empty on success.
    QString sendAllInBatches(const UniValue& inputs, int batch, const std::string& addr, const QString& title, QStringList& txids);
    //! The backup box. afterMove marks a vault move so the reminder stays until a backup is saved.
    void showBackupPrompt(bool afterMove = true);
    void backupDone(QDialog* d);
    //! Find which of these old keys hold coins and sweep them into a new vault without storing the keys.
    void sweepKeys(const QStringList& wifs, QLabel* status);
    QLabel* stepBackup{nullptr};
    // THC: health light, update notice and earnings line
    QLabel* healthBar{nullptr};
    QWidget* updateBar{nullptr};
    QLabel* updateText{nullptr};
    QLabel* earnLabel{nullptr};
    int thcMaturity{500};
    double uncoveredAmt{0}; // vault coins the running staker doesn't know about yet
    void refreshHealth(bool vaultStakingOn, bool regularOn, double inVault, double notVault);
    void refreshEarnings();
    QPushButton* backupNowBtn{nullptr};
    bool tokenScanOff{false};
};

//! Tokens added by themselves stay marked "not checked" until the owner marks them checked.
bool ThcTokenUnchecked(WalletModel* model, const QString& contract);
void ThcTokenSetChecked(WalletModel* model, const QString& contract);
//! A token the owner removed is never added again by itself.
void ThcTokenIgnore(WalletModel* model, const QString& contract);
//! Token payment links: thc:<vault>?req-token=<contract>&req-tokenamount=<amount>. The req- names make plain THC
//! payment screens refuse the link, so a token amount is never read as a THC amount.
QString ThcTokenPaymentLink(const QString& vault, const QString& contract, const QString& amount);
bool ThcParseTokenPaymentLink(const QString& link, QString& vault, QString& contract, QString& amount);

#endif // BITCOIN_QT_THCTOOLSPAGE_H
