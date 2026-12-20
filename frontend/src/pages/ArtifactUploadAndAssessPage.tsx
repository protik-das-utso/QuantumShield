import React, { useEffect, useState } from 'react';
import { UploadCloud, Globe, Sparkles, AlertTriangle, ShieldAlert, Play, CheckCircle2 } from 'lucide-react';
import { extractErrorMessage, qsApi } from '../services/quantumshieldApi';

interface Props {
  mode: 'upload' | 'process';
  selectedArtifactId: number | null;
  onArtifactUploaded: (artifact: any) => void;
  onAssessmentCreated: (assessment: any) => void;
}

const USE_CASES = [
  'Certificate Authority (CA)',
  'TLS/HTTPS Server Authentication',
  'TLS Client Authentication',
  'Document Signing',
  'Code Signing',
  'Email Security / S/MIME',
  'VPN / Secure Communication',
  'IoT Device Identity',
  'Enterprise PKI',
];

export const ArtifactUploadAndAssessPage: React.FC<Props> = ({
  mode,
  selectedArtifactId,
  onArtifactUploaded,
  onAssessmentCreated,
}) => {
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [artifacts, setArtifacts] = useState<any[]>([]);
  const [samples, setSamples] = useState<any[]>([]);
  const [currentArtifact, setCurrentArtifact] = useState<any>(null);

  // Live domain scan
  const [domainInput, setDomainInput] = useState('github.com');
  const [scanningDomain, setScanningDomain] = useState(false);

  // Assessment form state
  const [artifactId, setArtifactId] = useState<number>(selectedArtifactId || 0);
  const [useCase, setUseCase] = useState(USE_CASES[1]);
  const [lifetimeYears, setLifetimeYears] = useState(5);
  const [criticality, setCriticality] = useState('High');
  const [sensitivity, setSensitivity] = useState('High');
  const [compatibility, setCompatibility] = useState('Medium');
  const [complexity, setComplexity] = useState('Medium');
  const [assessing, setAssessing] = useState(false);

  const loadArtifacts = async () => {
    try {
      const [list, smp] = await Promise.all([qsApi.listArtifacts(), qsApi.listSampleArtifacts()]);
      setArtifacts(list);
      setSamples(smp);
      if (!artifactId && list.length > 0) setArtifactId(list[0].id);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadArtifacts();
  }, []);

  useEffect(() => {
    if (selectedArtifactId) {
      setArtifactId(selectedArtifactId);
      qsApi.getArtifact(selectedArtifactId).then(setCurrentArtifact).catch(() => {});
    }
  }, [selectedArtifactId]);

  const handleFile = async (file: File) => {
    setError(null);
    const allowed = ['.pem', '.crt', '.cer', '.der', '.pub', '.csr'];
    const ext = '.' + (file.name.split('.').pop() || '').toLowerCase();
    if (!allowed.includes(ext)) {
      setError(`Unsupported file type '${ext}'. Allowed extensions: ${allowed.join(', ')}`);
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError('File exceeds 10 MB maximum upload limit.');
      return;
    }

    setUploading(true);
    setProgress(0);
    try {
      const res = await qsApi.uploadArtifact(file, setProgress);
      setCurrentArtifact(res);
      setArtifactId(res.id);
      await loadArtifacts();
      onArtifactUploaded(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const handleScanDomain = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setScanningDomain(true);
    try {
      const res = await qsApi.scanLiveDomain(domainInput.trim(), 443);
      setCurrentArtifact(res);
      setArtifactId(res.id);
      await loadArtifacts();
      onArtifactUploaded(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setScanningDomain(false);
    }
  };

  const handleAnalyzeSample = async (sampleName: string) => {
    setError(null);
    setUploading(true);
    try {
      const res = await qsApi.analyzeSampleArtifact(sampleName);
      setCurrentArtifact(res);
      setArtifactId(res.id);
      await loadArtifacts();
      onArtifactUploaded(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const runAssessment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!artifactId) {
      setError('Please scan a website, upload a file, or pick a sample certificate first.');
      return;
    }
    setError(null);
    setAssessing(true);
    try {
      const res = await qsApi.createAssessment({
        artifact_id: artifactId,
        use_case: useCase,
        confidentiality_lifetime_years: lifetimeYears,
        dependency_criticality: criticality,
        data_sensitivity: sensitivity,
        pqc_compatibility: compatibility,
        migration_complexity: complexity,
      });
      onAssessmentCreated(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAssessing(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 flex items-start gap-3 text-xs text-rose-200">
          <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Step 1A: Live Website TLS Certificate Scanner */}
      <div className="rounded-2xl border border-cyan-500/30 bg-[#0B1120] p-6">
        <div className="flex items-center gap-2 mb-1">
          <Globe className="h-5 w-5 text-cyan-400" />
          <h2 className="text-base font-bold text-white">Option 1: Inspect Any Live Website Certificate (Real TLS Scan)</h2>
        </div>
        <p className="text-xs text-slate-400 mb-4">
          Enter any public website domain (e.g., <code className="text-cyan-300">github.com</code>, <code className="text-cyan-300">google.com</code>, <code className="text-cyan-300">cloudflare.com</code>). QuantumShield connects over TLS and extracts its real X.509 certificate.
        </p>
        <form onSubmit={handleScanDomain} className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={domainInput}
            onChange={(e) => setDomainInput(e.target.value)}
            placeholder="github.com"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={scanningDomain}
            className="rounded-lg bg-cyan-600 hover:bg-cyan-500 px-5 py-2 text-xs font-semibold text-white disabled:opacity-50"
          >
            {scanningDomain ? 'Connecting via TLS...' : 'Scan Live Certificate'}
          </button>
        </form>
      </div>

      {/* Step 1B: File Upload + Sample Certificates */}
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-white">Option 2: Upload a Certificate, Public Key, or CSR File</h2>
            <p className="text-xs text-slate-400">
              Supports <code className="text-slate-300">.pem</code>, <code className="text-slate-300">.crt</code>, <code className="text-slate-300">.cer</code>, <code className="text-slate-300">.der</code>, <code className="text-slate-300">.pub</code>, and <code className="text-slate-300">.csr</code>.
            </p>
          </div>
          <span className="text-[11px] font-mono text-amber-300 bg-amber-500/10 border border-amber-500/30 px-2.5 py-1 rounded-lg">
            Private Keys Rejected Automatically
          </span>
        </div>

        <label
          onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            if (e.dataTransfer.files?.[0]) handleFile(e.dataTransfer.files[0]);
          }}
          className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 cursor-pointer transition-all ${
            dragActive ? 'border-cyan-400 bg-cyan-500/10' : 'border-slate-700 hover:border-cyan-500/60 bg-slate-900/40'
          }`}
        >
          <UploadCloud className="h-9 w-9 text-cyan-400 mb-2" />
          <p className="text-sm font-medium text-white">
            Drag & drop a file here, or <span className="text-cyan-400 underline">browse</span>
          </p>
          <p className="text-xs text-slate-400 mt-1">Max 10 MB • Real X.509 cryptographic parsing</p>
          <input
            type="file"
            className="hidden"
            accept=".pem,.crt,.cer,.der,.pub,.csr"
            onChange={(e) => { if (e.target.files?.[0]) handleFile(e.target.files[0]); }}
          />
        </label>

        {uploading && (
          <div>
            <div className="flex justify-between text-xs text-cyan-300 mb-1">
              <span>Parsing Cryptographic Artifact...</span>
              <span>{progress}%</span>
            </div>
            <div className="w-full bg-slate-800 rounded-full h-2">
              <div className="bg-cyan-500 h-2 rounded-full transition-all" style={{ width: `${progress}%` }} />
            </div>
          </div>
        )}

        {/* Option 3: Real Sample Certificates */}
        {samples.length > 0 && (
          <div className="pt-2 border-t border-slate-800">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-300 mb-2">
              <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
              Option 3: Or Test Immediately with a Real Generated Sample Certificate:
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {samples.map((s) => (
                <button
                  key={s.filename}
                  type="button"
                  onClick={() => handleAnalyzeSample(s.filename)}
                  className="text-left rounded-lg border border-slate-800 bg-slate-900/60 hover:border-cyan-500/50 p-3 transition-all"
                >
                  <div className="text-xs font-semibold text-cyan-300">{s.label}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{s.description}</div>
                </button>
              ))}
            </div>
          </div>
        )}

        {currentArtifact && (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4">
            <div className="flex items-center gap-2 text-emerald-400 text-xs font-semibold mb-2">
              <CheckCircle2 className="h-4 w-4" />
              Ready for Assessment: {currentArtifact.original_filename} ({currentArtifact.artifact_type})
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-slate-300">
              <div><span className="text-slate-500">Size:</span> {currentArtifact.file_size_bytes} bytes</div>
              <div className="truncate"><span className="text-slate-500">SHA-256:</span> <span className="font-mono">{currentArtifact.sha256_hash}</span></div>
              <div>
                <span className="text-slate-500">Detected:</span>{' '}
                {currentArtifact.detected_algorithms?.map((a: any) => a.algorithm_name).join(', ') || 'None'}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Step 2: Assessment Processing Configuration */}
      <form onSubmit={runAssessment} className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-5">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-cyan-400" />
          <h3 className="text-base font-bold text-white">
            {mode === 'process' ? 'Step 2: Configure & Run Security Assessment' : 'Step 2: Run Quantum Risk & Migration Assessment'}
          </h3>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs text-slate-300 mb-1">Parsed Certificate / Artifact</label>
            <select
              value={artifactId}
              onChange={(e) => setArtifactId(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            >
              <option value={0}>-- Select an artifact --</option>
              {artifacts.map((a) => (
                <option key={a.id} value={a.id}>{a.original_filename} ({a.artifact_type})</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Where is this used? (Use Case)</label>
            <select
              value={useCase}
              onChange={(e) => setUseCase(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            >
              {USE_CASES.map((uc) => <option key={uc} value={uc}>{uc}</option>)}
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">How long must data stay secret? (Years)</label>
            <input
              type="number"
              min={1}
              max={50}
              value={lifetimeYears}
              onChange={(e) => setLifetimeYears(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">How critical is this system?</label>
            <select value={criticality} onChange={(e) => setCriticality(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white">
              {['Critical', 'High', 'Medium', 'Low'].map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Data Sensitivity</label>
            <select value={sensitivity} onChange={(e) => setSensitivity(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white">
              {['Critical', 'High', 'Medium', 'Low'].map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Expected PQC Compatibility</label>
            <select value={compatibility} onChange={(e) => setCompatibility(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white">
              {['High', 'Medium', 'Low'].map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={assessing || !artifactId}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:from-cyan-400 hover:to-blue-500 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {assessing ? 'Analyzing Certificate & Generating Plan...' : 'Analyze & Generate Migration Plan'}
        </button>
      </form>
    </div>
  );
};
