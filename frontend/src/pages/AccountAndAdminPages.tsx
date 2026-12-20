import React, { useEffect, useState } from 'react';
import { Shield, Users, Settings, Info, Brain, Upload, CheckCircle2, AlertTriangle } from 'lucide-react';
import { AuthUser, extractErrorMessage, qsApi } from '../services/quantumshieldApi';

interface Props {
  view: 'profile' | 'admin' | 'system-settings' | 'about';
  user: AuthUser | null;
}

export const AccountAndAdminPages: React.FC<Props> = ({ view, user }) => {
  const [users, setUsers] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [anchors, setAnchors] = useState<any[]>([]);
  const [settings, setSettings] = useState<any[]>([]);
  const [mlStatus, setMlStatus] = useState<any>(null);
  const [mlFile, setMlFile] = useState<File | null>(null);
  const [anchorName, setAnchorName] = useState('');
  const [anchorFile, setAnchorFile] = useState<File | null>(null);
  const [training, setTraining] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    setErr(null);
    if (view === 'admin') {
      qsApi.getMlStatus().then(setMlStatus).catch(() => {});
      qsApi.listTrustAnchors().then(setAnchors).catch(() => {});
      if (user?.role === 'Administrator') {
        qsApi.listUsers().then(setUsers).catch(() => {});
        qsApi.listAuditLogs().then(setLogs).catch(() => {});
      } else if (user?.role === 'Researcher') {
        qsApi.listAuditLogs().then(setLogs).catch(() => {});
      }
    } else if (view === 'system-settings') {
      qsApi.listSettings().then(setSettings).catch((e) => setErr(extractErrorMessage(e)));
    }
  }, [view, user]);

  const handleTrainMl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mlFile) return;
    setTraining(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await qsApi.trainMlModel(mlFile, 'QuantumShield Custom RF Model');
      setMlStatus(res);
      setMsg(`Model trained successfully on ${res.dataset_rows} rows (Test Accuracy: ${(res.accuracy * 100).toFixed(1)}%).`);
    } catch (error) {
      setErr(extractErrorMessage(error));
    } finally {
      setTraining(false);
    }
  };

  if (view === 'profile') {
    return (
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 max-w-2xl space-y-4">
        <h2 className="text-base font-bold text-white">User Profile</h2>
        <div className="grid grid-cols-2 gap-4 text-xs">
          <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Full Name</span><span className="text-white font-semibold">{user?.full_name}</span></div>
          <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Username</span><span className="text-cyan-400 font-mono">{user?.username}</span></div>
          <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Email</span><span className="text-white">{user?.email}</span></div>
          <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Role</span><span className="text-emerald-400 font-semibold">{user?.role}</span></div>
          <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800 col-span-2"><span className="text-slate-400 block">Organization</span><span className="text-white">{user?.organization || 'Not specified'}</span></div>
        </div>
      </div>
    );
  }

  if (view === 'system-settings') {
    return (
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
        <h2 className="text-base font-bold text-white flex items-center gap-2"><Settings className="h-5 w-5 text-cyan-400" /> System Settings</h2>
        {err && <p className="text-xs text-amber-300">{err}</p>}
        <div className="space-y-2 text-xs">
          {settings.map((s) => (
            <div key={s.key} className="flex justify-between items-center rounded-lg border border-slate-800 bg-slate-900/50 p-3">
              <div>
                <div className="font-mono text-cyan-300">{s.key}</div>
                <div className="text-slate-400 text-[11px]">{s.description}</div>
              </div>
              <span className="font-mono text-white bg-slate-800 px-2.5 py-1 rounded">{s.value}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (view === 'about') {
    return (
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-5 text-xs text-slate-300 leading-relaxed">
        <div className="flex items-center gap-3">
          <Shield className="h-7 w-7 text-cyan-400" />
          <div>
            <h2 className="text-lg font-bold text-white">About QuantumShield</h2>
            <p className="text-cyan-400">Intelligent PKI Security Assessment and Post-Quantum Migration Recommendation Platform (FYDP Phase-1)</p>
          </div>
        </div>

        <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 space-y-1.5">
          <h3 className="text-sm font-semibold text-amber-300 flex items-center gap-2"><Info className="h-4 w-4" /> Research Restrictions & Methodology</h3>
          <ul className="list-disc pl-5 space-y-1">
            <li>QuantumShield does <strong>not</strong> break RSA, ECC, or other public-key cryptography and does not simulate a real quantum computer.</li>
            <li>Numerical assessment scores are application-defined heuristics and <strong>not</strong> official NIST security ratings.</li>
            <li>The optional Random Forest ML predictor provides migration prioritization decision-support only and never replaces standards-based cryptographic rules.</li>
            <li>CRL and OCSP online revocation checking is explicitly disclosed as disabled when not executed.</li>
          </ul>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-1">
            <h3 className="text-sm font-semibold text-white">Authoritative Standards Referenced</h3>
            <p>• NIST FIPS 203 — ML-KEM (Key Encapsulation)</p>
            <p>• NIST FIPS 204 — ML-DSA (Digital Signatures)</p>
            <p>• NIST FIPS 205 — SLH-DSA (Stateless Hash-Based Signatures)</p>
            <p>• NIST IR 8547 — Transition to PQC Standards</p>
            <p>• RFC 5280, RFC 8446 (TLS 1.3), RFC 7696</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-1">
            <h3 className="text-sm font-semibold text-white">Known Limitations</h3>
            <p>• SLH-DSA (FIPS 205) and FN-DSA (Draft FIPS 206) keygen/signing are unavailable in the installed Python cryptography 50.0.2 library and are represented via standards metadata.</p>
            <p>• Cross-source benchmark records in the Evidence Library reflect published literature environments and are not controlled head-to-head runs.</p>
          </div>
        </div>
      </div>
    );
  }

  // Admin Dashboard
  return (
    <div className="space-y-6">
      {msg && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300 flex items-center gap-2"><CheckCircle2 className="h-4 w-4" /> {msg}</div>}
      {err && <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300 flex items-center gap-2"><AlertTriangle className="h-4 w-4" /> {err}</div>}

      {/* ML Model Training & Evaluation */}
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
        <h2 className="text-base font-bold text-white flex items-center gap-2">
          <Brain className="h-5 w-5 text-cyan-400" />
          ML Model Training & Evaluation (RandomForestClassifier)
        </h2>
        {mlStatus?.model_available && (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Dataset</span><span className="text-white font-semibold">{mlStatus.dataset_filename} ({mlStatus.dataset_rows} rows)</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Test Accuracy</span><span className="text-emerald-400 font-bold">{(mlStatus.accuracy * 100).toFixed(1)}%</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Macro F1</span><span className="text-cyan-400 font-bold">{(mlStatus.f1_macro * 100).toFixed(1)}%</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Macro Precision</span><span className="text-white font-bold">{(mlStatus.precision_macro * 100).toFixed(1)}%</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">CV F1 Mean</span><span className="text-white font-bold">{mlStatus.cv_f1_mean ? `${(mlStatus.cv_f1_mean * 100).toFixed(1)}%` : 'N/A'}</span></div>
          </div>
        )}
        <form onSubmit={handleTrainMl} className="flex flex-wrap items-center gap-3 text-xs">
          <input type="file" accept=".csv,.xlsx" onChange={(e) => setMlFile(e.target.files?.[0] || null)} className="text-slate-300" />
          <button type="submit" disabled={!mlFile || training} className="flex items-center gap-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 px-4 py-2 font-semibold text-white disabled:opacity-50">
            <Upload className="h-3.5 w-3.5" />
            {training ? 'Training...' : 'Upload Dataset & Retrain'}
          </button>
        </form>
      </div>

      {/* Users Management (Admin only) */}
      {users.length > 0 && (
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-3">
          <h3 className="text-sm font-bold text-white flex items-center gap-2"><Users className="h-4 w-4 text-cyan-400" /> Users & RBAC</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr><th className="py-2 pr-4">Username</th><th className="py-2 pr-4">Email</th><th className="py-2 pr-4">Role</th><th className="py-2">Status</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-200">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-2 pr-4 font-mono">{u.username}</td>
                    <td className="py-2 pr-4">{u.email}</td>
                    <td className="py-2 pr-4">
                      <select
                        value={u.role}
                        onChange={async (e) => {
                          await qsApi.updateUserRole(u.id, e.target.value, u.is_active);
                          setUsers(await qsApi.listUsers());
                        }}
                        className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-cyan-300"
                      >
                        <option value="Administrator">Administrator</option>
                        <option value="Researcher">Researcher</option>
                        <option value="Standard User">Standard User</option>
                      </select>
                    </td>
                    <td className="py-2">{u.is_active ? 'Active' : 'Disabled'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Trust Anchors & Audit Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-3">
          <h3 className="text-sm font-bold text-white">Configured Trust Anchors ({anchors.length})</h3>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!anchorFile || !anchorName.trim()) return;
              setErr(null);
              try {
                await qsApi.addTrustAnchor(anchorName.trim(), anchorFile);
                setAnchorName('');
                setAnchorFile(null);
                setAnchors(await qsApi.listTrustAnchors());
                setMsg('Trust anchor added.');
              } catch (error) {
                setErr(extractErrorMessage(error));
              }
            }}
            className="flex flex-wrap items-center gap-2 text-xs pb-2 border-b border-slate-800"
          >
            <input required placeholder="Anchor Name" value={anchorName} onChange={(e) => setAnchorName(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <input required type="file" accept=".pem,.crt,.cer" onChange={(e) => setAnchorFile(e.target.files?.[0] || null)} className="text-slate-300" />
            <button type="submit" className="rounded bg-cyan-600 hover:bg-cyan-500 px-3 py-1.5 font-semibold text-white">+ Add Anchor</button>
          </form>
          <div className="space-y-2 text-xs">
            {anchors.map((a) => (
              <div key={a.id} className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
                <div className="font-semibold text-white">{a.name}</div>
                <div className="text-slate-400 font-mono text-[11px] truncate">{a.fingerprint_sha256}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-3">
          <h3 className="text-sm font-bold text-white">Recent Audit Logs</h3>
          <div className="max-h-60 overflow-y-auto space-y-1.5 text-xs">
            {logs.slice(0, 20).map((l) => (
              <div key={l.id} className="flex justify-between border-b border-slate-800/60 pb-1">
                <span><span className="text-cyan-400 font-mono">{l.action}</span> ({l.username || 'system'})</span>
                <span className="text-slate-500">{l.created_at?.slice(0, 19)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
