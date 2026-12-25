import React from 'react';

/** Shows **bold** and "* " bullets from AI replies. Builds elements only, never raw HTML. */
export default function RichText({ text }) {
  const tidy = String(text).replace(/^(\s*)\* /gm, '$1• ').replace(/^#{1,4} +/gm, '');
  return tidy.split(/\*\*([^*\n]+)\*\*/g).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part));
}
