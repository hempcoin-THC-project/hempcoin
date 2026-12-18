// Add Appendix M (proof of the old chain) and the Dec 18 genesis rerun to the live audit.html. Refuses to run twice; stops if an anchor is missing.
function applyAuditPatchM(h, p) {
  if (h.includes('id="appendix-m"')) throw new Error('patch M already applied');
  if (!h.includes('id="appendix-l"')) throw new Error('Appendix L missing: apply patch L first');
  for (const [a, b] of p.replace) { if (!h.includes(a)) throw new Error('text not found: ' + a); h = h.split(a).join(b); }
  const at = (i, what) => { h = h.slice(0, i) + what + h.slice(i); };
  const find = (m, from) => { const i = h.indexOf(m, from); if (i < 0) throw new Error('anchor not found: ' + m); return i; };
  at(find('</tbody>', find('id="checklist"')), p.checklist_rows);
  at(find('</tbody>', find('id="findings"')), p.finding_rows);
  const g = find('id="genesis"'); const d = find('Done December 12', g); at(find('</li>', d) + 5, p.genesis_li);
  at(find('</table>', find('id="record"')), p.record_row);
  const l = find('id="appendix-l"'); const le = find('</section>', l) + 10; at(le, '\n' + p.section);
  const nl = '<a href="#appendix-l">Appendix L</a>'; at(find(nl) + nl.length, p.navlink);
  return h;
}
