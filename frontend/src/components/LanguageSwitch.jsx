import React from 'react';
import { language, setLanguage } from '../i18n/translate';

export default function LanguageSwitch({ className = '' }) {
  return (
    <div className={`inline-flex overflow-hidden rounded-lg border border-slate-300 text-xs no-print ${className}`} role="group" aria-label="Language" data-no-translate>
      {[['en', 'English'], ['ne', 'नेपाली']].map(([value, name]) => (
        <button key={value} type="button" lang={value} aria-pressed={language() === value} onClick={() => setLanguage(value)}
          className={`px-2.5 py-1.5 font-semibold ${language() === value ? 'bg-teal-700 text-white' : 'bg-white text-slate-700 hover:bg-slate-100'}`}>{name}</button>
      ))}
    </div>
  );
}
