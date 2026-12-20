import axios from 'axios';

export const http = axios.create({
  baseURL: '/api',
  timeout: 30000,
});

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('qs_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) return detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ');
    return err.message;
  }
  return err instanceof Error ? err.message : 'Unexpected error';
}

export interface AuthUser {
  id: number;
  email: string;
  username: string;
  full_name: string;
  organization?: string;
  role: string;
  is_active: boolean;
  last_login_at?: string;
  created_at?: string;
}

export const qsApi = {
  // Auth
  login: (username_or_email: string, password: string) =>
    http.post<{ access_token: string; token_type: string; user: AuthUser }>('/auth/login', { username_or_email, password }).then((r) => r.data),
  register: (payload: { email: string; username: string; full_name: string; organization?: string; password: string }) =>
    http.post<{ access_token: string; token_type: string; user: AuthUser }>('/auth/register', payload).then((r) => r.data),
  logout: () => http.post('/auth/logout').then((r) => r.data),
  me: () => http.get<AuthUser>('/auth/me').then((r) => r.data),

  // Dashboard
  getDashboardSummary: () => http.get('/dashboard/summary').then((r) => r.data),
  getDashboardCharts: () => http.get('/dashboard/charts').then((r) => r.data),
  getDashboardActivity: () => http.get('/dashboard/activity').then((r) => r.data),

  // Artifacts & Certificates
  uploadArtifact: (file: File, onProgress?: (pct: number) => void) => {
    const fd = new FormData();
    fd.append('file', file);
    return http.post('/artifacts/upload', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total));
      },
    }).then((r) => r.data);
  },
  listArtifacts: () => http.get('/artifacts').then((r) => r.data),
  listSampleArtifacts: () => http.get('/artifacts/samples').then((r) => r.data),
  analyzeSampleArtifact: (sampleName: string) => http.post(`/artifacts/analyze-sample/${encodeURIComponent(sampleName)}`).then((r) => r.data),
  scanLiveDomain: (hostname: string, port: number = 443) => http.post('/artifacts/scan-domain', { hostname, port }).then((r) => r.data),
  getArtifact: (id: number) => http.get(`/artifacts/${id}`).then((r) => r.data),
  deleteArtifact: (id: number) => http.delete(`/artifacts/${id}`).then((r) => r.data),
  getCertificate: (id: number) => http.get(`/certificates/${id}`).then((r) => r.data),
  getCertificateChain: (id: number) => http.get(`/certificates/${id}/chain`).then((r) => r.data),

  // Assessments, Recommendations, Roadmaps
  createAssessment: (payload: {
    artifact_id: number;
    use_case: string;
    confidentiality_lifetime_years: number;
    dependency_criticality: string;
    data_sensitivity: string;
    pqc_compatibility: string;
    migration_complexity: string;
  }) => http.post('/assessments', payload).then((r) => r.data),
  listAssessments: () => http.get('/assessments').then((r) => r.data),
  getAssessment: (id: number) => http.get(`/assessments/${id}`).then((r) => r.data),
  getRoadmap: (assessmentId: number) => http.get(`/roadmaps/${assessmentId}`).then((r) => r.data),
  listRecommendations: () => http.get('/recommendations').then((r) => r.data),

  // Algorithms, Suitability, Hybrid, Evidence
  listAlgorithms: (fn?: string) => http.get('/algorithms', { params: fn ? { function: fn } : {} }).then((r) => r.data),
  compareAlgorithms: (fn: 'digital_signature' | 'key_establishment') =>
    http.get('/algorithms/compare', { params: { function: fn } }).then((r) => r.data),
  getSuitability: (use_case?: string, target_algorithm?: string) =>
    http.get('/suitability', { params: { use_case, target_algorithm } }).then((r) => r.data),
  getHybrid: () => http.get('/hybrid').then((r) => r.data),
  listEvidence: (params?: { verification_status?: string; cryptographic_function?: string }) =>
    http.get('/evidence', { params }).then((r) => r.data),
  createEvidence: (payload: Record<string, unknown>) => http.post('/evidence', payload).then((r) => r.data),

  // ML Predictor
  getMlSchema: () => http.get('/ml/schema').then((r) => r.data),
  getMlStatus: () => http.get('/ml/status').then((r) => r.data),
  trainMlModel: (file: File, modelName: string) => {
    const fd = new FormData();
    fd.append('file', file);
    return http.post('/ml/train', fd, {
      params: { model_name: modelName },
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then((r) => r.data);
  },
  predictMlPriority: (payload: Record<string, unknown>) => http.post('/ml/predict', payload).then((r) => r.data),

  // Reports
  generateReport: (assessmentId: number) => http.post(`/reports/generate/${assessmentId}`).then((r) => r.data),
  listReports: () => http.get('/reports').then((r) => r.data),
  downloadReportBlob: (reportId: number) =>
    http.get(`/reports/${reportId}/download`, { responseType: 'blob' }).then((r) => r.data),

  // Admin
  listUsers: () => http.get('/admin/users').then((r) => r.data),
  updateUserRole: (userId: number, role_name: string, is_active: boolean) =>
    http.put(`/admin/users/${userId}/role`, { role_name, is_active }).then((r) => r.data),
  listAuditLogs: () => http.get('/admin/audit-logs').then((r) => r.data),
  listSettings: () => http.get('/admin/settings').then((r) => r.data),
  upsertSetting: (key: string, value: string, description?: string) =>
    http.put('/admin/settings', { key, value, description }).then((r) => r.data),
  listTrustAnchors: () => http.get('/admin/trust-anchors').then((r) => r.data),
  addTrustAnchor: (name: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return http.post('/admin/trust-anchors', fd, {
      params: { name },
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then((r) => r.data);
  },
  deleteTrustAnchor: (id: number) => http.delete(`/admin/trust-anchors/${id}`).then((r) => r.data),
};
