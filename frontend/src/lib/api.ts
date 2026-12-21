const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  private async request<T>(endpoint: string, config: RequestInit = {}): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;
    const headers: Record<string, string> = { ...config.headers as Record<string, string> };
    if (!(config.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(url, { ...config, headers });

    if (!response.ok) {
      const body: unknown = await response.json().catch(() => null);
      throw new Error(extractDetail(body) || `HTTP ${response.status}`);
    }
    return response.json();
  }

  private get<T>(endpoint: string): Promise<T> {
    return this.request<T>(endpoint, { method: "GET" });
  }
  private post<T>(endpoint: string, body?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: "POST",
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  }

  async getJobs(params?: Record<string, unknown>) {
    return this.get<PaginatedResponse<Job>>(`/api/jobs/${toQuery(params)}`);
  }
  async getJob(id: string) {
    return this.get<Job>(`/api/jobs/${id}`);
  }
  async discoverJobs() {
    const token = process.env.NEXT_PUBLIC_DISCOVER_TOKEN;
    return this.request<DiscoverResult>("/api/jobs/discover", {
      method: "POST",
      headers: token ? { "X-Discover-Token": token } : {},
    });
  }
  async getSourceCounts() {
    return this.get<JobSourceCount[]>("/api/jobs/sources");
  }
  async uploadResume(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    return this.request<ResumeProfile>("/api/jobs/resume", { method: "POST", body: formData });
  }
  async getResumeProfile() {
    return this.get<ResumeProfile | null>("/api/jobs/resume/profile");
  }
  async extractResumeText(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    return this.request<ResumeTextResponse>("/api/jobs/resume/extract", {
      method: "POST",
      body: formData,
    });
  }
  async parseResumeText(rawText: string) {
    return this.post<ParsedResumeData>("/api/jobs/resume/parse", { raw_text: rawText });
  }
  async updateResumeProfile(profile: ResumeProfileUpdate) {
    return this.request<ResumeProfile>("/api/jobs/resume/profile", {
      method: "PUT",
      body: JSON.stringify(profile),
    });
  }
  async getMatchedJobs(params?: Record<string, unknown>) {
    return this.get<MatchedJob[]>(`/api/jobs/matched${toQuery(params)}`);
  }
  async markApplied(id: string) {
    return this.post<Job>(`/api/jobs/${id}/apply`);
  }
  async unmarkApplied(id: string) {
    return this.request<Job>(`/api/jobs/${id}/apply`, { method: "DELETE" });
  }
  async draftCoverLetter(payload: CoverLetterRequest) {
    return this.post<CoverLetterResponse>("/api/jobs/cover-letter", payload);
  }
  async generateApplicationPack(jobId: string, resumeText: string, applicantName: string, consent: boolean) {
    const formData = new FormData();
    formData.append("resume_text", resumeText);
    formData.append("applicant_name", applicantName);
    formData.append("consent", String(consent));
    return this.request<ApplicationPackResponse>(`/api/jobs/${encodeURIComponent(jobId)}/application-pack`, {
      method: "POST",
      body: formData,
    });
  }
}

/** Pull a human-readable message out of a FastAPI error body ({"detail": ...}). */
function extractDetail(body: unknown): string {
  if (!body || typeof body !== "object" || !("detail" in body)) return "";
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{ loc, msg, type }, ...]
    return detail
      .map((item) =>
        item && typeof item === "object" && "msg" in item
          ? String((item as { msg: unknown }).msg)
          : "",
      )
      .filter(Boolean)
      .join(" ");
  }
  return "";
}

function toQuery(params?: Record<string, unknown>): string {
  if (!params) return "";
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null) searchParams.append(key, String(value));
  });
  const qs = searchParams.toString();
  return qs ? `?${qs}` : "";
}

export const api = new ApiClient(API_BASE_URL);

export function formatSalary(min: number | null, max: number | null): string | null {
  if (min && max) return `$${(min / 1000).toFixed(0)}k–$${(max / 1000).toFixed(0)}k`;
  if (min) return `$${(min / 1000).toFixed(0)}k+`;
  if (max) return `up to $${(max / 1000).toFixed(0)}k`;
  return null;
}

export function formatDate(dateStr: string | null): string | null {
  if (!dateStr) return null;
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return null;
  const diffSec = Math.round((d.getTime() - Date.now()) / 1000);
  const abs = Math.abs(diffSec);
  if (abs < 60) return "just now";
  const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  if (abs < 3600) return rtf.format(Math.round(diffSec / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diffSec / 3600), "hour");
  if (abs < 7 * 86400) return rtf.format(Math.round(diffSec / 86400), "day");
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

export function formatDateFull(dateStr: string | null): string | null {
  if (!dateStr) return null;
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export interface DeadlineInfo {
  label: string;
  closed: boolean;
}

export function formatDeadline(dateStr: string | null): DeadlineInfo | null {
  if (!dateStr) return null;
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return null;
  const closed = d.getTime() < Date.now();
  return {
    label: d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }),
    closed,
  };
}

export interface Job {
  id: string;
  title: string;
  company: { id?: string; name: string } | null;
  location: string | null;
  remote: boolean;
  salary_min: number | null;
  salary_max: number | null;
  url: string | null;
  description: string | null;
  skills: string[];
  experience_level: string | null;
  employment_type: string | null;
  source_type: string | null;
  posted_at: string | null;
  deadline: string | null;
  applied_at: string | null;
  created_at: string;
}

export interface DiscoverResult {
  message: string;
  new_jobs: number;
  sources_checked: number;
  errors: string[];
}

export interface JobSourceCount {
  source_type: string;
  job_count: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export interface ResumeProfile {
  id: string;
  filename: string;
  raw_text: string;
  skills: string[];
  job_titles: string[];
  experience_years: number | null;
  education: string[];
  created_at: string;
}

export interface ResumeProfileUpdate {
  raw_text: string;
  skills: string[];
  job_titles: string[];
  experience_years: number | null;
  education: string[];
}

export interface ResumeTextResponse {
  raw_text: string;
}

export interface ParsedResumeData {
  skills: string[];
  job_titles: string[];
  experience_years: number | null;
  education: string[];
}

export interface MatchedJob {
  job: Job;
  match_score: number;
  matched_skills: string[];
}

export interface CoverLetterRequest {
  job_id?: string;
  url?: string;
  name?: string;
  requirements?: string[];
}

export interface CoverLetterResponse {
  text: string;
  job_id: string;
  matched_skills: string[];
}

export interface ApplicationPackResponse {
  resume_latex: string;
  cover_letter_latex: string;
  resume_pdf_base64: string;
  cover_letter_pdf_base64: string;
  matched_job_skills: string[];
  unmatched_job_skills: string[];
  review_note: string;
}
