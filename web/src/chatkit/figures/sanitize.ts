/* SVG from a model, reduced to shapes and words. */
import { FigureError } from './solve';

const TAGS = new Set('svg g defs title desc path rect circle ellipse line polyline polygon text tspan textpath marker lineargradient radialgradient stop clippath mask pattern symbol use style filter fegaussianblur feoffset feblend femerge femergenode feflood fecomposite fecolormatrix fedropshadow'.split(' '));
const BAD_CSS = /url\s*\(\s*(?!['"]?#)|@import|expression\s*\(|javascript:|image-set|src\s*\(/i;

export function cleanSvg(source: string): SVGSVGElement {
  if (source.length > 400_000) throw new FigureError('The picture is too large.');
  const cut = source.slice(Math.max(0, source.search(/<svg[\s>]/i)));
  const read = (x: string, as: DOMParserSupportedType) => new DOMParser().parseFromString(x, as);
  const whole = cut.replace(/^<svg\b[^>]*/i, (tag) => tag.replace(/^<svg/i, `<svg${/\sxmlns\s*=/i.test(tag) ? '' : ' xmlns="http://www.w3.org/2000/svg"'}${/xlink:/.test(cut) && !/xmlns:xlink\s*=/i.test(tag) ? ' xmlns:xlink="http://www.w3.org/1999/xlink"' : ''}`));
  let doc: Document = read(whole, 'image/svg+xml'), root = doc.documentElement as unknown as SVGSVGElement;
  // A browser forgives what XML does not, such as &nbsp;. Nothing runs in a parsed page that is never shown.
  if (root.localName.toLowerCase() !== 'svg' || doc.querySelector('parsererror')) { doc = read(cut, 'text/html'); root = doc.querySelector('svg') as SVGSVGElement; }
  if (!root) throw new FigureError('The picture is not valid SVG.');
  const walk = (el: Element) => {
    for (const a of [...el.attributes]) {
      const name = a.name.toLowerCase();
      const local = name === 'href' || name === 'xlink:href';
      if (name.startsWith('on') || (local && !a.value.trim().startsWith('#')) || name === 'src' || name === 'xml:base' || (!local && BAD_CSS.test(a.value))) el.removeAttribute(a.name);
    }
    for (const kid of [...el.childNodes]) {
      if (kid.nodeType === 3) continue;
      if (kid.nodeType !== 1 || !TAGS.has((kid as Element).localName.toLowerCase())) { kid.remove(); continue; }
      if ((kid as Element).localName.toLowerCase() === 'style' && BAD_CSS.test(kid.textContent ?? '')) { kid.remove(); continue; }
      walk(kid as Element);
    }
  };
  walk(root);
  return root;
}
