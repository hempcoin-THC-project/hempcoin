// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <qt/thcnotify.h>

#include <algorithm>

#include <QApplication>
#include <QClipboard>
#include <QFrame>
#include <QGraphicsOpacityEffect>
#include <QLabel>
#include <QPointer>
#include <QPropertyAnimation>
#include <QRegularExpression>
#include <QSequentialAnimationGroup>
#include <QTimer>
#include <QVBoxLayout>
#include <QWidget>

namespace ThcToast {
namespace {
// Toasts that are on screen, so a second one stacks under the first instead of on top of it.
QList<QPointer<QFrame>>& live()
{
    static QList<QPointer<QFrame>> list;
    return list;
}

void place(QWidget* host)
{
    int y = 64;
    for (auto& t : live()) {
        if (!t) continue;
        t->move(host->width() - t->width() - 24, y);
        y += t->height() + 10;
    }
}
} // namespace

void show(QWidget* anywhere_in_window, const QString& title, const QString& text, Kind kind, int ms)
{
    if (!anywhere_in_window) return;
    QWidget* host = anywhere_in_window->window();
    if (!host) return;

    QString edge, glow, icon;
    switch (kind) {
    case Kind::Mega:     edge = "#f5c542"; glow = "#3a2e05"; icon = QString::fromUtf8("\xF0\x9F\x8F\x86"); break; // trophy
    case Kind::Jackpot:  edge = "#f5c542"; glow = "#2c2a08"; icon = QString::fromUtf8("\xF0\x9F\x8E\x89"); break; // party popper
    case Kind::Win:      edge = "#4cc95a"; glow = "#0f2a14"; icon = QString::fromUtf8("\xF0\x9F\x8C\xBF"); break; // herb
    case Kind::Received: edge = "#4cc95a"; glow = "#0f2a14"; icon = QString::fromUtf8("\xE2\xAC\x87"); break;     // down arrow
    case Kind::Warning:  edge = "#ff8a80"; glow = "#3a1210"; icon = QString::fromUtf8("\xE2\x9A\xA0"); break;     // warning sign
    }

    auto* box = new QFrame(host);
    box->setObjectName("thcToast");
    box->setAttribute(Qt::WA_TransparentForMouseEvents); // never needs or takes a click
    box->setAttribute(Qt::WA_ShowWithoutActivating);
    box->setStyleSheet(QString("#thcToast{background:%1;border:2px solid %2;border-radius:14px;}"
                               "#thcToast QLabel{background:transparent;color:#eaf6ec;}")
                           .arg(glow, edge));
    auto* l = new QVBoxLayout(box);
    l->setContentsMargins(18, 12, 18, 14);
    l->setSpacing(2);
    auto* t = new QLabel(QString("<span style='font-size:20px'>%1</span>&nbsp; <b style='font-size:16px;color:%2'>%3</b>")
                             .arg(icon, edge, title.toHtmlEscaped()));
    auto* s = new QLabel(text.toHtmlEscaped());
    s->setWordWrap(true);
    s->setStyleSheet("font-size:13px;");
    l->addWidget(t);
    l->addWidget(s);
    box->setFixedWidth(360);
    box->adjustSize();

    auto* fx = new QGraphicsOpacityEffect(box);
    fx->setOpacity(0.0);
    box->setGraphicsEffect(fx);
    live().removeAll(nullptr);
    live().append(box);
    place(host);
    box->show();
    box->raise();

    auto* fadeIn = new QPropertyAnimation(fx, "opacity", box);
    fadeIn->setDuration(350);
    fadeIn->setStartValue(0.0);
    fadeIn->setEndValue(1.0);
    auto* fadeOut = new QPropertyAnimation(fx, "opacity", box);
    fadeOut->setDuration(900);
    fadeOut->setStartValue(1.0);
    fadeOut->setEndValue(0.0);
    auto* seq = new QSequentialAnimationGroup(box);
    seq->addAnimation(fadeIn);
    seq->addPause(std::max(1500, ms));
    seq->addAnimation(fadeOut);
    QPointer<QWidget> h(host);
    QObject::connect(seq, &QSequentialAnimationGroup::finished, box, [box, h] {
        live().removeAll(box);
        box->deleteLater();
        if (h) place(h);
    });
    seq->start();
}
} // namespace ThcToast

bool ThcLooksLikeAddress(const QString& s)
{
    static const QRegularExpression re("^(?:[1-9A-HJ-NP-Za-km-z]{26,36}|(?:thc|tthc|qc|tq|qcrt|bc|tb|bcrt)1[02-9ac-hj-np-z]{20,120})$",
                                       QRegularExpression::CaseInsensitiveOption);
    const QString t = s.trimmed();
    return t.size() >= 26 && t.size() <= 130 && !t.contains(' ') && re.match(t).hasMatch();
}

ThcClipboardGuard* ThcClipboardGuard::instance()
{
    static ThcClipboardGuard* g = new ThcClipboardGuard(qApp);
    return g;
}

ThcClipboardGuard::ThcClipboardGuard(QObject* parent) : QObject(parent)
{
    if (QClipboard* cb = QApplication::clipboard()) {
        connect(cb, &QClipboard::dataChanged, this, &ThcClipboardGuard::changed);
    }
}

void ThcClipboardGuard::changed()
{
    const QString now = QApplication::clipboard()->text().trimmed();
    const QDateTime at = QDateTime::currentDateTimeUtc();
    // Malware that swaps addresses replaces a freshly copied address within a fraction of a second.
    if (ThcLooksLikeAddress(now) && ThcLooksLikeAddress(m_last) && now != m_last && m_lastAt.isValid() && m_lastAt.msecsTo(at) < 1500) {
        m_swappedFrom = m_last;
        m_swappedTo = now;
        if (QWidget* w = QApplication::activeWindow()) {
            ThcToast::show(w, tr("Check that address"),
                           tr("Something changed the address you just copied. Compare the address you paste with the original before sending."),
                           ThcToast::Kind::Warning, 9000);
        }
    }
    m_last = now;
    m_lastAt = at;
}

bool ThcClipboardGuard::wasSwappedIn(const QString& address, QString* original) const
{
    if (m_swappedTo.isEmpty() || address.trimmed() != m_swappedTo) return false;
    if (original) *original = m_swappedFrom;
    return true;
}
