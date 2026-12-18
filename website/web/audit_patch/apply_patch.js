// Apply audit_patch.json to the live audit.html text. Returns the merged HTML or throws if an anchor is missing.
// Usage in a browser: const merged = applyAuditPatch(liveHtml, patchObject);
function applyAuditPatch(h, p) {
  if (h.includes('id="appendix-a"')) throw new Error('patch already applied');
  const ins = (marker, what, before, from) => {
    const i = h.indexOf(marker, from || 0);
    if (i < 0) throw new Error('anchor not found: ' + marker);
    const at = before ? i : i + marker.length;
    h = h.slice(0, at) + what + h.slice(at);
  };
  for (const [a, b] of p.replace) { if (!h.includes(a)) throw new Error('text not found: ' + a); h = h.split(a).join(b); }
  // checklist rows: before the first </tbody> after the checklist heading
  ins('</tbody>', p.checklist_rows, true, h.indexOf('id="checklist"'));
  // findings rows: before the first </tbody> after the findings heading
  ins('</tbody>', p.finding_rows, true, h.indexOf('id="findings"'));
  // new sections: just before the section that holds "The earlier testing record"
  const e = h.indexOf('The earlier testing record');
  if (e < 0) throw new Error('anchor not found: earlier testing record');
  const s = h.lastIndexOf('<section', e);
  h = h.slice(0, s) + p.sections + h.slice(s);
  // nav line: after the "Earlier testing record" nav paragraph
  const n = h.indexOf('<p class="anav"><span>Earlier testing record:');
  if (n < 0) throw new Error('anchor not found: earlier nav');
  const ne = h.indexOf('</p>', n) + 4;
  h = h.slice(0, ne) + '\n' + p.nav + h.slice(ne);
  return h;
}
