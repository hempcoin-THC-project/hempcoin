#ifndef RECEIVETOKENPAGE_H
#define RECEIVETOKENPAGE_H

#include <QDialog>

namespace Ui {
class ReceiveTokenPage;
}
class PlatformStyle;

class ReceiveTokenPage : public QDialog
{
    Q_OBJECT

public:
    explicit ReceiveTokenPage(const PlatformStyle *platformStyle, QWidget *parent = 0);
    ~ReceiveTokenPage();

    void setAddress(QString address);
    void setSymbol(QString symbol);
    //! The token this page is for; the QR code then carries a token payment link (with an amount if one is typed).
    void setTokenData(const QString& contract, int decimals);

private Q_SLOTS:
    void on_copyAddressClicked();

private:
    Ui::ReceiveTokenPage *ui;
    QString m_address;
    QString m_contract;
    int m_decimals{0};
    class QLineEdit* m_amount{nullptr};
    class QLabel* m_linkNote{nullptr};
    QString m_link;

    void createQRCode();

    const PlatformStyle *platformStyle;
};

#endif // RECEIVETOKENPAGE_H
