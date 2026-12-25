import React from 'react';
import { Link } from 'react-router-dom';
import Credit from '../components/Credit';

const DOCS = {
  privacy: ['Privacy notice (draft)', [
    ['What we store', 'Your account details, business profiles, questionnaire answers, costs, reports and AI conversations.'],
    ['AI processing', 'When you use the AI Advisor or AI report suggestions, your question, business profile, questionnaire answers and calculated figures are sent to Google Gemini. Google’s terms for the service apply: on the unpaid tier, Google may use this content to improve its products and human reviewers may read it. Do not enter passwords, identity numbers, confidential business secrets or other people’s personal data.'],
    ['Who can see it', 'You. System administrators can access business records for support and data administration. AI conversations are not shown to administrators in the application.'],
    ['Your choices', 'Settings lets you download your data or delete your account. Deletion removes your businesses, reports and conversations from the live database; backups expire according to the operator’s schedule.'],
  ]],
  terms: ['Terms of use (draft)', [
    ['Planning aid only', 'BizPilot AI does not provide legal, tax, financial or investment advice, and does not guarantee any result.'],
    ['Your responsibility', 'Check registration, tax, employment and permit requirements with the relevant authority before acting.'],
    ['Acceptable use', 'Do not attempt to access other users’ data, upload malicious files or misuse the AI service.'],
  ]],
};

export default function Legal({ kind }) {
  const [title, parts] = DOCS[kind];
  return (
    <div className="max-w-2xl mx-auto p-6 space-y-4">
      <h1>{title}</h1>
      <p className="text-amber-800 bg-amber-50 rounded-xl p-3 text-sm">This draft has not been reviewed by a lawyer and must be reviewed before public launch.</p>
      {parts.map(([heading, text]) => <div key={heading} className="card"><h2>{heading}</h2><p className="mt-2 text-sm leading-6">{text}</p></div>)}
      <Link to="/" className="text-teal-700 underline text-sm">Back to BizPilot</Link>
      <Credit className="text-xs text-slate-500" />
    </div>
  );
}
