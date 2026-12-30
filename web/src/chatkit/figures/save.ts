/** Saves a drawn figure as a PNG at twice its size, on the page's own ground. */
export async function savePng(svg: SVGSVGElement, name: string): Promise<void> {
  const copy = svg.cloneNode(true) as SVGSVGElement;
  // A standalone picture cannot see the page's styles, so they go along with it.
  const from = [svg, ...svg.querySelectorAll('*')], to = [copy, ...copy.querySelectorAll('*')];
  const props = ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'stroke-linecap', 'stroke-linejoin', 'opacity', 'fill-opacity', 'font-family', 'font-size', 'font-weight', 'font-style', 'letter-spacing', 'text-anchor', 'dominant-baseline', 'paint-order', 'color', 'display'];
  from.forEach((el, i) => { const c = getComputedStyle(el), t = to[i] as SVGElement; for (const p of props) { const v = c.getPropertyValue(p); if (v) t.style.setProperty(p, v); } });
  const box = svg.viewBox.baseVal, w = box?.width || svg.clientWidth, h = box?.height || svg.clientHeight, pad = 24, scale = Math.max(2, 1600 / w);
  copy.setAttribute('width', String(w * scale)); copy.setAttribute('height', String(h * scale));
  copy.style.maxWidth = 'none';
  const own = getComputedStyle(document.documentElement).getPropertyValue('--font-ui').split(',')[0]!.replace(/['"]/g, '').trim();
  const face = (await Promise.all([own, ...(svg.querySelector('.ck-var') ? ['KaTeX_Math'] : [])].map((f) => fontFace(f).catch(() => '')))).join('');
  if (face) { const s = document.createElementNS('http://www.w3.org/2000/svg', 'style'); s.textContent = face; copy.prepend(s); }
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(copy))}`;
  await img.decode();
  const canvas = document.createElement('canvas');
  canvas.width = Math.round((w + pad * 2) * scale); canvas.height = Math.round((h + pad * 2) * scale);
  const g = canvas.getContext('2d')!;
  g.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--paper').trim() || '#fff';
  g.fillRect(0, 0, canvas.width, canvas.height);
  g.drawImage(img, pad * scale, pad * scale, w * scale, h * scale);
  const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r, 'image/png'));
  if (!blob) throw new Error('no picture');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'figure'}.png`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
}

/** A font of the page, written into the picture, because a picture cannot load one. */
async function fontFace(want: string): Promise<string> {
  for (const sheet of document.styleSheets) {
    let rules: CSSRuleList;
    try { rules = sheet.cssRules; } catch { continue; } // another site's sheet
    for (const r of rules) {
      if (!(r instanceof CSSFontFaceRule) || (want === 'KaTeX_Math' && !(r.style.getPropertyValue('font-style') === 'italic' && /^(400|normal|)$/.test(r.style.getPropertyValue('font-weight')))) || r.style.getPropertyValue('font-family').replace(/['"]/g, '').trim() !== want) continue;
      const src = /url\(["']?([^"')]+)/.exec(r.style.getPropertyValue('src'))?.[1];
      if (!src) continue;
      const blob = await (await fetch(new URL(src, sheet.href ?? document.baseURI))).blob();
      const data = await new Promise<string>((ok, no) => { const f = new FileReader(); f.onload = () => ok(String(f.result)); f.onerror = no; f.readAsDataURL(blob); });
      return `@font-face{font-family:'${want}';src:url(${data}) format('woff2');font-weight:${r.style.getPropertyValue('font-weight') || '400 900'};font-style:${r.style.getPropertyValue('font-style') || 'normal'}}`;
    }
  }
  return '';
}
