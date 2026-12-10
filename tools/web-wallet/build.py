import base64, re
kf = open('/home/claude/thc/keyfinder/THC_Key_Finder.html').read()
lib = kf[kf.index('// ---------- small helpers ----------'):kf.index('// ---------- UI ----------')]
lib = '\n'.join(l for l in lib.split('\n') if 'updateNet' not in l)
t = open('wallet_template.html').read()
b = lambda p: base64.b64encode(open(p, 'rb').read()).decode()
t = t.replace('__LIB__', lib).replace('__LOGO__', b('/home/claude/thc/brand/weblogo.png')).replace('__ICON64__', b('/home/claude/thc/brand/coin64.png')).replace('__ICON128__', b('/home/claude/thc/brand/coin128.png'))
open('HempCoin_THC_Wallet.html', 'w').write(t)
print(len(t))
