// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_QT_THCNOTIFY_H
#define BITCOIN_QT_THCNOTIFY_H

#include <QDateTime>
#include <QObject>
#include <QString>

class QWidget;

/** A small message that slides in at the top right of the wallet window and goes away by itself.
 *  It never takes a click and never blocks the window (mouse clicks pass straight through it). */
namespace ThcToast {
enum class Kind { Win, Jackpot, Mega, Received, Warning };
void show(QWidget* anywhere_in_window, const QString& title, const QString& text, Kind kind, int ms = 6000);
} // namespace ThcToast

/** Watches the clipboard for address swapping malware: something replaces an address the
 *  person just copied with a different address a moment later. */
class ThcClipboardGuard : public QObject
{
    Q_OBJECT
public:
    static ThcClipboardGuard* instance();
    /** If this address is one that replaced a just copied address, return the original. */
    bool wasSwappedIn(const QString& address, QString* original) const;

private:
    explicit ThcClipboardGuard(QObject* parent);
    void changed();
    QString m_last, m_swappedFrom, m_swappedTo;
    QDateTime m_lastAt;
};

/** True for strings shaped like a HempCoin address (old style, bech32 or vault). */
bool ThcLooksLikeAddress(const QString& s);

#endif // BITCOIN_QT_THCNOTIFY_H
