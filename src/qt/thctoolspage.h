// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#ifndef BITCOIN_QT_THCTOOLSPAGE_H
#define BITCOIN_QT_THCTOOLSPAGE_H

#include <QWidget>

#include <string>

class ClientModel;
class PlatformStyle;
class WalletModel;
class QLabel;
class QTimer;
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
    void importOldKeys();
    void quantumVault();
    void jackpots();
    void networkVote();
    void myStaking();
    void openUrl(const QString& url);

private:
    UniValue rpc(const std::string& method, const UniValue& params, bool wallet = true);
    QString rpcError(const std::exception_ptr& e) const;
    QWidget* statCard(const QString& title, QLabel** value, QLabel** sub, const QString& accent);
    void addTile(QGridLayout* grid, int index, const QString& title, const QString& text, const char* slot);
    void addTileSignal(QGridLayout* grid, int index, const QString& title, const QString& text, void (ThcToolsPage::*sig)());

    WalletModel* walletModel{nullptr};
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
};

#endif // BITCOIN_QT_THCTOOLSPAGE_H
