// Shows the interface in Nepali by replacing English text on the page as it appears.
// What people type, AI answers and report text are left as they are.
import { exact, patterns } from './ne';

export const language = () => (localStorage.getItem('bizpilot_language') === 'ne' ? 'ne' : 'en');

export function setLanguage(value) {
  localStorage.setItem('bizpilot_language', value);
  window.location.reload();
}

/** One piece of interface text in the chosen language (also used for chart labels). */
export function t(value) {
  if (language() !== 'ne' || typeof value !== 'string') return value;
  const core = value.replace(/\s+/g, ' ').trim();
  const [, body, star] = core.match(/^(.*?)( \*)?$/);
  let found = exact.get(body);
  if (found === undefined) {
    const rule = patterns.find(([pattern]) => pattern.test(body));
    // Nested text such as "Largest monthly cost: Salaries and benefits" is translated too.
    if (rule) found = body.replace(rule[0], rule[1]).replace(/: ([A-Za-z][A-Za-z ]+?) \(/, (m, name) => `: ${exact.get(name) || name} (`);
  }
  if (found === undefined) return value;
  return value.match(/^\s*/)[0] + found + (star || '') + value.match(/\s*$/)[0];
}

const SKIP = 'textarea, script, style, [data-no-translate]';
const ATTRIBUTES = ['placeholder', 'aria-label', 'title'];

function apply(node) {
  if (node.nodeType === Node.TEXT_NODE) {
    const parent = node.parentElement;
    if (!parent || parent.closest(SKIP)) return;
    const next = t(node.nodeValue);
    if (next === node.nodeValue) return;
    // An option without a value submits its text, so keep the English one as its value.
    if (parent.tagName === 'OPTION' && !parent.hasAttribute('value')) parent.setAttribute('value', node.nodeValue);
    node.nodeValue = next;
  } else if (node.nodeType === Node.ELEMENT_NODE && !node.closest('script, style, [data-no-translate]')) {
    ATTRIBUTES.forEach((name) => {
      const value = node.getAttribute(name);
      if (value && t(value) !== value) node.setAttribute(name, t(value));
    });
    node.childNodes.forEach(apply);
  }
}

export function startTranslating() {
  if (language() !== 'ne') return;
  document.documentElement.lang = 'ne';
  new MutationObserver((changes) => changes.forEach((change) => {
    if (change.type === 'childList') change.addedNodes.forEach(apply);
    else apply(change.target);
  })).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRIBUTES });
  apply(document.body);
}
