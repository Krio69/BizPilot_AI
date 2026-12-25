import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';

export default function AccessDenied() {
  return (
    <div className="card text-center max-w-md mx-auto" role="alert">
      <ShieldAlert className="mx-auto text-rose-600" size={36} />
      <h1 className="mt-3">403 · Access denied</h1>
      <p className="mt-2 text-sm text-slate-600">This area is for platform administrators.</p>
      <Link className="btn mt-4" to="/dashboard">Go to my dashboard</Link>
    </div>
  );
}
