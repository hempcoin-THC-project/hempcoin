#ifndef QRCTOKEN_H
#define QRCTOKEN_H

#include <qt/sendtokenpage.h>
#include <qt/receivetokenpage.h>
#include <qt/addtokenpage.h>

#include <QWidget>
#include <QModelIndex>
#include <QAbstractItemModel>
#include <QPointer>

class WalletModel;
class ClientModel;
class TokenTransactionView;
class TokenListWidget;
class PlatformStyle;
class QMenu;
class ThcToolsPage;
class QTimer;

namespace Ui {
class QRCToken;
}

class QRCToken : public QWidget
{
    Q_OBJECT

public:
    explicit QRCToken(const PlatformStyle *platformStyle, QWidget *parent = 0);
    ~QRCToken();

    void setModel(WalletModel *_model);
    void setClientModel(ClientModel *clientModel);
    //! THC Tools does token details, send to many and the automatic token search.
    void setThcTools(ThcToolsPage* tools);

Q_SIGNALS:
    // Fired when a message should be reported to the user
    void message(const QString &title, const QString &message, unsigned int style);

public Q_SLOTS:
    void on_goToSendTokenPage();
    void on_goToReceiveTokenPage();
    void on_goToAddTokenPage();
    void on_currentTokenChanged(QModelIndex index);
    void on_dataChanged(const QModelIndex &topLeft, const QModelIndex &bottomRight, const QVector<int> &roles = QVector<int>());
    void on_currentChanged(QModelIndex current, QModelIndex previous);
    void on_rowsInserted(QModelIndex index, int first, int last);
    void contextualMenu(const QPoint &);
    void copyTokenAddress();
    void copyTokenBalance();
    void copyTokenName();
    void copySenderAddress();
    void removeToken();
    void on_sendToken(const QModelIndex& index);
    void on_receiveToken(const QModelIndex& index);
    void on_addToken();

private:
    Ui::QRCToken *ui;
    SendTokenPage* m_sendTokenPage;
    ReceiveTokenPage* m_receiveTokenPage;
    AddTokenPage* m_addTokenPage;
    QPointer<WalletModel> m_model;
    ClientModel* m_clientModel;
    QAction *m_sendAction;
    QAction *m_receiveAction;
    QAction *m_addTokenAction;
    QString m_selectedTokenHash;
    TokenTransactionView *m_tokenTransactionView;
    const PlatformStyle *m_platformStyle;
    QMenu *contextMenu;
    QModelIndex indexMenu;
    TokenListWidget* m_tokenList;
    QPointer<ThcToolsPage> m_thcTools;
    QTimer* m_autoAddTimer{nullptr};
    void tokenDetailsAt(const QModelIndex& index);
    void runAutoAdd();
};

#endif // QRCTOKEN_H
