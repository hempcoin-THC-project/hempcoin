// Add Appendix L (platform readiness) to the live audit.html, after Appendix K. Throws if anchors are missing or if already applied.
function applyAuditPatchL(h, p) {
  if (h.includes('id="appendix-l"')) throw new Error('patch L already applied');
  if (!h.includes('id="appendix-k"')) throw new Error('Appendix K missing: apply the first patch first');
  for (const [a, b] of p.replace) { if (!h.includes(a)) throw new Error('text not found: ' + a); h = h.split(a).join(b); }
  const ins = (marker, what, from) => { const i = h.indexOf(marker, from); if (i < 0) throw new Error('anchor not found: ' + marker); h = h.slice(0, i) + what + h.slice(i); };
  ins('</tbody>', p.checklist_rows, h.indexOf('id="checklist"'));
  ins('</tbody>', p.finding_rows, h.indexOf('id="findings"'));
  const k = h.indexOf('id="appendix-k"'); const kEnd = h.indexOf('</section>', k) + '</section>'.length;
  h = h.slice(0, kEnd) + '\n' + p.section + h.slice(kEnd);
  const n = h.indexOf('<a href="#appendix-k">Appendix K</a>'); if (n < 0) throw new Error('anchor not found: nav K');
  const ne = n + '<a href="#appendix-k">Appendix K</a>'.length; h = h.slice(0, ne) + p.navlink + h.slice(ne);
  return h;
}
