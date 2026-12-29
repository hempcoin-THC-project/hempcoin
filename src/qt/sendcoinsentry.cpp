// Copyright (c) 2011-2022 The Bitcoin Core developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <qt/sendcoinsentry.h>
#include <qt/forms/ui_sendcoinsentry.h>

#include <qt/addressbookpage.h>
#include <qt/addresstablemodel.h>
#include <qt/guiutil.h>
#include <qt/optionsmodel.h>
#include <qt/platformstyle.h>
#include <qt/walletmodel.h>

#include <QApplication>
#include <QDateTime>
#include <QGridLayout>
#include <QLabel>
#include <QVBoxLayout>
#include <univalue.h>
#include <interfaces/node.h>
#include <QClipboard>

SendCoinsEntry::SendCoinsEntry(const PlatformStyle *_platformStyle, QWidget *parent) :
    QWidget(parent),
    ui(new Ui::SendCoinsEntry),
    platformStyle(_platformStyle)
{
    ui->setupUi(this);

    ui->addressBookButton->setIcon(platformStyle->MultiStatesIcon(":/icons/address-book", PlatformStyle::PushButtonIcon));
    ui->pasteButton->setIcon(platformStyle->MultiStatesIcon(":/icons/editpaste", PlatformStyle::PushButtonIcon));
    ui->deleteButton->setIcon(platformStyle->MultiStatesIcon(":/icons/remove_entry", PlatformStyle::PushButtonIcon));

    if (platformStyle->getUseExtraSpacing())
        ui->payToLayout->setSpacing(4);

    GUIUtil::setupAddressWidget(ui->payTo, this);
    ui->payTo->setPlaceholderText(tr("Address, or a name like tim.thc"));

    // THC names: a line under Pay To that shows where a typed name goes.
    m_nameInfo = new QLabel(this);
    m_nameInfo->setWordWrap(true);
    m_nameInfo->setTextInteractionFlags(Qt::TextSelectableByMouse);
    m_nameInfo->hide();
    auto* grid = qobject_cast<QGridLayout*>(ui->payToLayout->parentWidget() ? ui->payToLayout->parentWidget()->layout() : nullptr);
    const int idx = grid ? grid->indexOf(ui->payToLayout) : -1;
    if (idx >= 0) {
        int row = 0, col = 0, rs = 0, cs = 0;
        grid->getItemPosition(idx, &row, &col, &rs, &cs);
        auto* v = new QVBoxLayout();
        v->setSpacing(2);
        grid->removeItem(ui->payToLayout);
        v->addLayout(ui->payToLayout);
        v->addWidget(m_nameInfo);
        grid->addLayout(v, row, col, rs, cs);
    } else {
        ui->payToLayout->addWidget(m_nameInfo);
    }

    // format tool buttons
    GUIUtil::formatToolButtons(ui->addressBookButton, ui->pasteButton, ui->deleteButton);
    // Connect signals
    connect(ui->payAmount, &BitcoinAmountField::valueChanged, this, &SendCoinsEntry::payAmountChanged);
    connect(ui->checkboxSubtractFeeFromAmount, &QCheckBox::toggled, this, &SendCoinsEntry::subtractFeeFromAmountChanged);
    connect(ui->deleteButton, &QPushButton::clicked, this, &SendCoinsEntry::deleteClicked);
    connect(ui->useAvailableBalanceButton, &QPushButton::clicked, this, &SendCoinsEntry::useAvailableBalanceClicked);
}

SendCoinsEntry::~SendCoinsEntry()
{
    delete ui;
}

void SendCoinsEntry::on_pasteButton_clicked()
{
    // Paste text from clipboard into recipient field
    ui->payTo->setText(QApplication::clipboard()->text());
}

void SendCoinsEntry::on_addressBookButton_clicked()
{
    if(!model)
        return;
    AddressBookPage dlg(platformStyle, AddressBookPage::ForSelection, AddressBookPage::SendingTab, this);
    dlg.setModel(model->getAddressTableModel());
    if(dlg.exec())
    {
        ui->payTo->setText(dlg.getReturnValue());
        ui->payAmount->setFocus();
    }
}

void SendCoinsEntry::on_payTo_textChanged(const QString &address)
{
    resolveName(address);
    // A label filled in for an earlier name should not stay on a different payee.
    const QString before = ui->addAsLabel->text();
    if (updateLabel(m_nameAddress.isEmpty() ? address : m_nameAddress)) {
        m_autoLabel = ui->addAsLabel->text();
    } else if (!m_autoLabel.isEmpty() && before == m_autoLabel) {
        ui->addAsLabel->clear();   // a label the person typed themselves is kept
        m_autoLabel.clear();
    }
}

bool SendCoinsEntry::resolveName(const QString& text)
{
    m_nameAddress.clear();
    m_nameText.clear();
    const QString key = GUIUtil::thcNameKey(text);
    if (key.isEmpty() || !model) {
        m_nameInfo->hide();
        return false;
    }
    m_nameText = key + ".thc";
    UniValue res;
    try {
        UniValue params(UniValue::VARR);
        params.push_back(key.toStdString());
        res = model->node().executeRpc("resolvename", params, "");
    } catch (...) {
        res = UniValue(UniValue::VOBJ);
    }
    const std::string status = res.isObject() && res.exists("status") ? res["status"].get_str() : "";
    QString html;
    if (status == "registered" && !res["address"].get_str().empty()) {
        m_nameAddress = QString::fromStdString(res["address"].get_str());
        const int64_t age = res["age_days"].getInt<int64_t>();
        html = tr("%1 goes to %2").arg(m_nameText.toHtmlEscaped(), "<b>" + m_nameAddress.toHtmlEscaped() + "</b>");
        if (age < 30) {
            const QString when = age == 0 ? tr("today") : age == 1 ? tr("yesterday") : tr("%1 days ago").arg(age);
            html += "<br><span style='color:#c05000'>" +
                    tr("Careful: this name is new (registered %1). Check the address with the person before you send.").arg(when) +
                    "</span>";
        }
    } else if (status == "expired") {
        html = "<span style='color:#c00000'>" + tr("%1 has run out and pays nobody right now. Ask the person for their address.").arg(m_nameText.toHtmlEscaped()) + "</span>";
    } else if (status == "reserved") {
        html = "<span style='color:#c00000'>" + tr("%1 is reserved and not in use yet. Check the spelling.").arg(m_nameText.toHtmlEscaped()) + "</span>";
    } else if (status == "free") {
        html = "<span style='color:#c00000'>" + tr("Nobody owns %1. Check the spelling.").arg(m_nameText.toHtmlEscaped()) + "</span>";
    } else if (status == "no_registry") {
        html = "<span style='color:#c00000'>" + tr("THC names are not available on this network yet.") + "</span>";
    } else {
        html = "<span style='color:#c00000'>" + tr("%1 could not be looked up.").arg(m_nameText.toHtmlEscaped()) + "</span>";
    }
    m_nameInfo->setText(html);
    m_nameInfo->show();
    return !m_nameAddress.isEmpty();
}

void SendCoinsEntry::setModel(WalletModel *_model)
{
    this->model = _model;

    if (_model && _model->getOptionsModel())
        connect(_model->getOptionsModel(), &OptionsModel::displayUnitChanged, this, &SendCoinsEntry::updateDisplayUnit);

    clear();
}

void SendCoinsEntry::clear()
{
    // clear UI elements for normal payment
    ui->payTo->clear();
    m_nameAddress.clear();
    m_nameText.clear();
    if (m_nameInfo) m_nameInfo->hide();
    ui->addAsLabel->clear();
    ui->payAmount->clear();
    if (model && model->getOptionsModel()) {
        ui->checkboxSubtractFeeFromAmount->setChecked(model->getOptionsModel()->getSubFeeFromAmount());
    }
    ui->messageTextLabel->clear();
    ui->messageTextLabel->hide();
    ui->messageLabel->hide();

    // update the display unit, to not use the default ("BTC")
    updateDisplayUnit();
}

void SendCoinsEntry::checkSubtractFeeFromAmount()
{
    ui->checkboxSubtractFeeFromAmount->setChecked(true);
}

void SendCoinsEntry::deleteClicked()
{
    Q_EMIT removeEntry(this);
}

void SendCoinsEntry::useAvailableBalanceClicked()
{
    Q_EMIT useAvailableBalance(this);
}

bool SendCoinsEntry::validate(interfaces::Node& node)
{
    if (!model)
        return false;

    // Check input validity
    bool retval = true;

    // A name is looked up again right before sending, so the payment uses where it points now.
    if (!GUIUtil::thcNameKey(ui->payTo->text()).isEmpty()) {
        if (!resolveName(ui->payTo->text())) {
            ui->payTo->setValid(false);
            retval = false;
        }
    }
    const QString payAddress = m_nameAddress.isEmpty() ? ui->payTo->text() : m_nameAddress;

    if (retval && !model->validateAddress(payAddress))
    {
        ui->payTo->setValid(false);
        retval = false;
    }

    if (!ui->payAmount->validate())
    {
        retval = false;
    }

    // Sending a zero amount is invalid
    if (ui->payAmount->value(nullptr) <= 0)
    {
        ui->payAmount->setValid(false);
        retval = false;
    }

    // Reject dust outputs:
    if (retval && GUIUtil::isDust(node, payAddress, ui->payAmount->value())) {
        ui->payAmount->setValid(false);
        retval = false;
    }

    return retval;
}

SendCoinsRecipient SendCoinsEntry::getValue()
{
    recipient.address = m_nameAddress.isEmpty() ? ui->payTo->text() : m_nameAddress;
    recipient.label = ui->addAsLabel->text();
    if (!m_nameAddress.isEmpty() && recipient.label.isEmpty()) recipient.label = m_nameText;
    recipient.amount = ui->payAmount->value();
    recipient.message = ui->messageTextLabel->text();
    recipient.fSubtractFeeFromAmount = (ui->checkboxSubtractFeeFromAmount->checkState() == Qt::Checked);

    return recipient;
}

QWidget *SendCoinsEntry::setupTabChain(QWidget *prev)
{
    QWidget::setTabOrder(prev, ui->payTo);
    QWidget::setTabOrder(ui->payTo, ui->addAsLabel);
    QWidget *w = ui->payAmount->setupTabChain(ui->addAsLabel);
    QWidget::setTabOrder(w, ui->checkboxSubtractFeeFromAmount);
    QWidget::setTabOrder(ui->checkboxSubtractFeeFromAmount, ui->addressBookButton);
    QWidget::setTabOrder(ui->addressBookButton, ui->pasteButton);
    QWidget::setTabOrder(ui->pasteButton, ui->deleteButton);
    return ui->deleteButton;
}

void SendCoinsEntry::setValue(const SendCoinsRecipient &value)
{
    recipient = value;
    {
        // message
        ui->messageTextLabel->setText(recipient.message);
        ui->messageTextLabel->setVisible(!recipient.message.isEmpty());
        ui->messageLabel->setVisible(!recipient.message.isEmpty());

        ui->addAsLabel->clear();
        ui->payTo->setText(recipient.address); // this may set a label from addressbook
        if (!recipient.label.isEmpty()) // if a label had been set from the addressbook, don't overwrite with an empty label
            ui->addAsLabel->setText(recipient.label);
        ui->payAmount->setValue(recipient.amount);
    }
}

void SendCoinsEntry::setAddress(const QString &address)
{
    ui->payTo->setText(address);
    ui->payAmount->setFocus();
}

void SendCoinsEntry::setAmount(const CAmount &amount)
{
    ui->payAmount->setValue(amount);
}

bool SendCoinsEntry::isClear()
{
    return ui->payTo->text().isEmpty();
}

void SendCoinsEntry::setFocus()
{
    ui->payTo->setFocus();
}

void SendCoinsEntry::updateDisplayUnit()
{
    if (model && model->getOptionsModel()) {
        ui->payAmount->setDisplayUnit(model->getOptionsModel()->getDisplayUnit());
    }
}

void SendCoinsEntry::changeEvent(QEvent* e)
{
    if (e->type() == QEvent::PaletteChange) {
        ui->addressBookButton->setIcon(platformStyle->SingleColorIcon(QStringLiteral(":/icons/address-book")));
        ui->pasteButton->setIcon(platformStyle->SingleColorIcon(QStringLiteral(":/icons/editpaste")));
        ui->deleteButton->setIcon(platformStyle->SingleColorIcon(QStringLiteral(":/icons/remove")));
    }

    QWidget::changeEvent(e);
}

bool SendCoinsEntry::updateLabel(const QString &address)
{
    if(!model)
        return false;

    // Fill in label from address book, if address has an associated label
    QString associatedLabel = model->getAddressTableModel()->labelForAddress(address);
    if(!associatedLabel.isEmpty())
    {
        ui->addAsLabel->setText(associatedLabel);
        return true;
    }

    return false;
}
