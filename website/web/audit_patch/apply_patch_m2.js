// Patch M2: swap in the KMD evidence version of Appendix M and update the related rows. Stops if anything is missing or already applied.
function applyAuditPatchM2(h, p) {
  if (h.includes('M.3 What the KMD chain proves')) throw new Error('patch M2 already applied');
  const find = (m, from) => { const i = h.indexOf(m, from || 0); if (i < 0) throw new Error('anchor not found: ' + m.slice(0, 60)); return i; };
  for (const [a, b] of p.replace) { if (!h.includes(a)) throw new Error('text not found: ' + a.slice(0, 60)); h = h.split(a).join(b); }
  // Appendix M: replace everything inside its <section ...> tag
  const s = find('id="appendix-m"'); const open = h.indexOf('>', s) + 1; const close = find('</section>', open);
  h = h.slice(0, open) + p.m_inner + h.slice(close);
  // replace a table row identified by its first cell
  const swapRow = (cell, row, scopeId) => { const sc = find('id="' + scopeId + '"'); const c = find('<td>' + cell + '</td>', sc);
    const a = h.lastIndexOf('<tr>', c); const b = find('</tr>', c) + 5; h = h.slice(0, a) + row + h.slice(b); return a + row.length; };
  swapRow('34', p.row34, 'checklist');
  swapRow('P-6', p.p6, 'findings');
  const end7 = swapRow('P-7', p.p7, 'findings');
  h = h.slice(0, end7) + '\n' + p.p8 + h.slice(end7);
  // KMD line in section 3, before the December 18 rerun line
  const g = find('id="genesis"'); const d = find('<li>Done again December 18', g); h = h.slice(0, d) + p.kmd_li + h.slice(d);
  return h;
}
