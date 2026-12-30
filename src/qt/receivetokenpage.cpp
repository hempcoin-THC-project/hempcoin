#include <qt/receivetokenpage.h>
#include <qt/forms/ui_receivetokenpage.h>

#include <qt/guiutil.h>
#include <qt/guiconstants.h>
#include <qt/receiverequestdialog.h>
#include <qt/platformstyle.h>
#include <qt/thctoolspage.h>

#include <QBoxLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QRegularExpressionValidator>

ReceiveTokenPage::ReceiveTokenPage(const PlatformStyle *_platformStyle, QWidget *parent) :
    QDialog(parent),
    ui(new Ui::ReceiveTokenPage),
    platformStyle(_platformStyle)
{
    ui->setupUi(this);
    connect(ui->copyAddressButton, &QToolButton::clicked, this, &ReceiveTokenPage::on_copyAddressClicked);
    ui->copyAddressButton->setVisible(false);
    // Amount to ask for and a copyable token payment link (the QR code shows the same link).
    if (auto* top = qobject_cast<QBoxLayout*>(layout())) {
        auto* row = new QHBoxLayout;
        m_amount = new QLineEdit(this);
        m_amount->setPlaceholderText(tr("Amount to ask for (optional)"));
        m_amount->setValidator(new QRegularExpressionValidator(QRegularExpression("[0-9]{0,30}([.][0-9]{0,18})?"), m_amount));
        auto* copyLink = new QPushButton(tr("Copy payment link"), this);
        row->addWidget(m_amount, 1);
        row->addWidget(copyLink);
        m_linkNote = new QLabel(tr("Scan or paste this link in a HempCoin wallet: QRC Tokens, Send, Paste payment link."), this);
        m_linkNote->setWordWrap(true);
        int at = top->indexOf(ui->widgetAddress);
        top->insertLayout(at < 0 ? top->count() : at + 1, row);
        top->insertWidget(at < 0 ? top->count() : at + 2, m_linkNote);
        connect(m_amount, &QLineEdit::textChanged, this, [this] { createQRCode(); });
        connect(copyLink, &QPushButton::clicked, this, [this] { if (!m_link.isEmpty()) GUIUtil::setClipboard(m_link); });
    }
    setAddress("");
}

ReceiveTokenPage::~ReceiveTokenPage()
{
    delete ui;
}

void ReceiveTokenPage::setAddress(QString address)
{
    m_address = address;
    createQRCode();
}

void ReceiveTokenPage::setTokenData(const QString& contract, int decimals)
{
    m_contract = contract;
    m_decimals = decimals;
    if (m_amount && m_amount->property("contract").toString() != contract) { m_amount->clear(); m_amount->setProperty("contract", contract); }
}

void ReceiveTokenPage::setSymbol(QString symbol)
{
    QString addressText = symbol.isEmpty() ? "" : (QString("%1 %2:").arg(symbol, tr("Address")));
    ui->labelTokenAddressText->setText(addressText);
    setWindowTitle(QString("%1 %2").arg(symbol, tr("Receive")));
}

void ReceiveTokenPage::on_copyAddressClicked()
{
    if(!m_address.isEmpty())
        GUIUtil::setClipboard(m_address);
}

void ReceiveTokenPage::createQRCode()
{
    SendCoinsRecipient info;
    if(!m_address.isEmpty())
    {
        info.address = m_address;
        QString amount = m_amount ? m_amount->text().trimmed() : QString();
        if (amount.contains('.') && amount.section('.', 1).size() > m_decimals) amount = amount.left(amount.indexOf('.') + 1 + m_decimals);
        if (amount.endsWith('.')) amount.chop(1);
        QString uri = m_contract.isEmpty() ? GUIUtil::formatBitcoinURI(info) : ThcTokenPaymentLink(m_address, m_contract, amount);
        m_link = m_contract.isEmpty() ? QString() : uri;
        if(ui->lblQRCode->setQR(uri))
        {
            ui->widgetQRMargin->setVisible(true);
            ui->lblQRCode->setScaledContents(true);
        }
        else
        {
            ui->widgetQRMargin->setVisible(false);
        }
        ui->labelTokenAddress->setText(m_address);
        ui->copyAddressButton->setVisible(true);
    }
    else
    {
        ui->lblQRCode->clear();
        ui->labelTokenAddress->setText("");
        ui->labelTokenAddressText->setText("");
        ui->copyAddressButton->setVisible(false);
    }
}
