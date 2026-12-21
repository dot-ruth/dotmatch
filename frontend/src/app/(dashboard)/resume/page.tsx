"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api, ResumeProfile, ResumeProfileUpdate, MatchedJob } from "@/lib/api";
import { matchedDeck, saveDeck } from "@/lib/deck";
import Card from "@/components/Card";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import FileUpload from "@/components/FileUpload";
import JobCard from "@/components/JobCard";

export default function ResumePage() {
  const router = useRouter();
  const [resume, setResume] = useState<ResumeProfile | null>(null);
  const [matchedJobs, setMatchedJobs] = useState<MatchedJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [draft, setDraft] = useState<ResumeProfileUpdate | null>(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const rememberMatched = useCallback((list: MatchedJob[]) => {
    if (list.length > 0) {
      saveDeck(matchedDeck(list.map((m) => m.job.id), list.length));
    }
  }, []);

  const loadResume = useCallback(async () => {
    setLoadError(null);
    try {
      const profile = await api.getResumeProfile();
      setResume(profile);
      if (profile) {
        const matched = await api.getMatchedJobs({ limit: 10 });
        setMatchedJobs(matched);
        rememberMatched(matched);
      }
    } catch (e) {
      setLoadError(loadFailureMessage(e));
    } finally {
      setLoading(false);
    }
  }, [rememberMatched]);

  useEffect(() => {
    void loadResume();
  }, [loadResume]);

  async function handleUpload(file: File) {
    setError(null);
    try {
      const profile = await api.uploadResume(file);
      setResume(profile);
      const matched = await api.getMatchedJobs({ limit: 10 });
      setMatchedJobs(matched);
      rememberMatched(matched);
    } catch (e) {
      const message = e instanceof Error ? e.message : "Upload failed";
      setError(`We couldn't upload your resume: ${message}`);
      throw e;
    }
  }

  function startEditing() {
    if (!resume) return;
    setDraft({
      raw_text: resume.raw_text,
      skills: resume.skills,
      job_titles: resume.job_titles,
      experience_years: resume.experience_years,
      education: resume.education,
    });
    setEditError(null);
    setEditing(true);
  }

  function updateList(field: "skills" | "job_titles" | "education", value: string) {
    setDraft((current) => current && ({
      ...current,
      [field]: value.split(/\r?\n/).map((item) => item.trim()).filter(Boolean),
    }));
  }

  async function reparseDraft() {
    if (!draft || parsing) return;
    setParsing(true);
    setEditError(null);
    try {
      const parsed = await api.parseResumeText(draft.raw_text);
      setDraft((current) => current && ({ ...current, ...parsed }));
    } catch (reason) {
      setEditError(reason instanceof Error ? reason.message : "Could not re-extract CV details.");
    } finally {
      setParsing(false);
    }
  }

  async function saveEdits(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft || saving) return;
    setSaving(true);
    setEditError(null);
    try {
      const updated = await api.updateResumeProfile(draft);
      setResume(updated);
      setEditing(false);
      setDraft(null);
      try {
        const matched = await api.getMatchedJobs({ limit: 10 });
        setMatchedJobs(matched);
        rememberMatched(matched);
        setLoadError(null);
      } catch (reason) {
        const message = reason instanceof Error ? reason.message : "Could not refresh job matches.";
        setLoadError(`Your CV corrections were saved, but matches could not be refreshed: ${message}`);
      }
    } catch (reason) {
      setEditError(reason instanceof Error ? reason.message : "Could not save your CV corrections.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="p-6 lg:p-10">
        <div className="space-y-6">
          <div className="h-8 bg-surface-warm dark:bg-surface-dark-warm rounded-lg w-48 shimmer" />
          <div className="h-48 bg-surface-warm dark:bg-surface-dark-warm rounded-xl shimmer" />
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 lg:p-10 min-h-screen animate-fade-in">
      {/* Header */}
      <div className="mb-10">
        <p className="flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-[0.18em] text-forest dark:text-forest-muted font-bold mb-2">
          <span aria-hidden="true" className="w-1.5 h-1.5 rounded-full bg-forest dark:bg-forest-muted" />
          Match
        </p>
        <h1 className="font-display text-2xl lg:text-3xl font-bold text-ink dark:text-ink-dark mb-1">
          My Resume
        </h1>
        <p className="text-sm text-muted dark:text-muted-dark">
          Upload your resume to get personalized job matches
        </p>
        <p className="mt-3 max-w-2xl rounded-lg border border-ember/30 bg-ember/5 px-4 py-3 text-xs leading-relaxed text-muted dark:text-muted-dark" role="note">
          DotMatch has no accounts yet. Resume matching profiles are shared within a backend
          instance and stored in its configured snapshot. Use this feature only on a backend
          you control.
        </p>
      </div>

      {loadError && (
        <div className="mb-8 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 p-4 rounded-xl border border-red-200 bg-red-50 text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300" role="alert">
          <p className="text-sm">{loadError}</p>
          <Button size="sm" variant="secondary" onClick={loadResume}>Retry</Button>
        </div>
      )}

      {/* Upload Section */}
      {!resume ? (
        <Card className="p-8">
          <div className="max-w-xl mx-auto">
            <h2 className="font-display text-lg font-semibold text-ink dark:text-ink-dark mb-4">
              Upload your resume
            </h2>
            <p className="text-sm text-muted dark:text-muted-dark mb-6">
              We&apos;ll extract your skills and experience to find the best matching remote software engineering jobs.
            </p>
            <FileUpload onUpload={handleUpload} />
            {error && <p className="mt-4 text-sm text-red-600 dark:text-red-400" role="alert">{error}</p>}
          </div>
        </Card>
      ) : (
        <>
          {/* Resume Profile */}
          <Card className="p-6 mb-8">
            <div className="flex items-start justify-between gap-4 mb-6">
              <div>
                <h2 className="font-display text-lg font-semibold text-ink dark:text-ink-dark mb-1">
                  {resume.filename}
                </h2>
                <p className="text-xs text-subtle dark:text-subtle-dark">
                  Uploaded {new Date(resume.created_at).toLocaleDateString()}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" size="sm" onClick={startEditing}>Edit extracted data</Button>
                <Button variant="ghost" size="sm" onClick={() => { setResume(null); setMatchedJobs([]); }}>
                  Replace
                </Button>
              </div>
            </div>

            {/* Extracted Data */}
            <div className="grid sm:grid-cols-2 gap-6">
              {/* Skills */}
              <div>
                <h3 className="text-xs font-mono text-subtle dark:text-subtle-dark uppercase tracking-wider mb-3">
                  Detected Skills
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {resume.skills.length > 0 ? (
                    resume.skills.map((skill) => (
                      <Badge key={skill} variant="forest">{skill}</Badge>
                    ))
                  ) : (
                    <p className="text-sm text-muted dark:text-muted-dark">No skills detected</p>
                  )}
                </div>
              </div>

              {/* Job Titles */}
              <div>
                <h3 className="text-xs font-mono text-subtle dark:text-subtle-dark uppercase tracking-wider mb-3">
                  Detected Roles
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {resume.job_titles.length > 0 ? (
                    resume.job_titles.map((title) => (
                      <Badge key={title}>{title}</Badge>
                    ))
                  ) : (
                    <p className="text-sm text-muted dark:text-muted-dark">No roles detected</p>
                  )}
                </div>
              </div>

              {/* Experience */}
              <div>
                <h3 className="text-xs font-mono text-subtle dark:text-subtle-dark uppercase tracking-wider mb-3">
                  Experience
                </h3>
                {resume.experience_years ? (
                  <p className="text-sm text-ink dark:text-ink-dark font-medium">
                    {resume.experience_years} years
                  </p>
                ) : (
                  <p className="text-sm text-muted dark:text-muted-dark">Not detected</p>
                )}
              </div>

              {/* Education */}
              <div>
                <h3 className="text-xs font-mono text-subtle dark:text-subtle-dark uppercase tracking-wider mb-3">
                  Education
                </h3>
                {resume.education.length > 0 ? (
                  <div className="space-y-1">
                    {resume.education.map((edu) => (
                      <p key={edu} className="text-sm text-ink dark:text-ink-dark">{edu}</p>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-muted dark:text-muted-dark">Not detected</p>
                )}
              </div>
            </div>

            {editing && draft && (
              <form onSubmit={saveEdits} className="mt-6 space-y-4 border-t border-border dark:border-border-dark pt-5">
                <div>
                  <h3 className="text-sm font-semibold text-ink dark:text-ink-dark">Review and correct your CV data</h3>
                  <p className="mt-1 text-xs text-muted dark:text-muted-dark">
                    Re-run extraction on the text, then correct the fields as needed. These edits
                    update job matching and the CV text used for tailored applications.
                  </p>
                </div>
                <label className="block text-xs font-medium text-muted dark:text-muted-dark">
                  Extracted CV text
                  <textarea
                    value={draft.raw_text}
                    maxLength={30000}
                    rows={12}
                    required
                    onChange={(event) => setDraft({ ...draft, raw_text: event.target.value })}
                    className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm leading-relaxed text-ink dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-forest/30"
                  />
                </label>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  loading={parsing}
                  disabled={!draft.raw_text.trim()}
                  onClick={() => void reparseDraft()}
                >
                  Re-extract profile details from this text
                </Button>
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block text-xs font-medium text-muted dark:text-muted-dark">
                    Skills, one per line
                    <textarea
                      value={draft.skills.join("\n")}
                      rows={5}
                      onChange={(event) => updateList("skills", event.target.value)}
                      className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm text-ink dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-forest/30"
                    />
                  </label>
                  <label className="block text-xs font-medium text-muted dark:text-muted-dark">
                    Job titles, one per line
                    <textarea
                      value={draft.job_titles.join("\n")}
                      rows={5}
                      onChange={(event) => updateList("job_titles", event.target.value)}
                      className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm text-ink dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-forest/30"
                    />
                  </label>
                  <label className="block text-xs font-medium text-muted dark:text-muted-dark">
                    Education, one entry per line
                    <textarea
                      value={draft.education.join("\n")}
                      rows={5}
                      onChange={(event) => updateList("education", event.target.value)}
                      className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm text-ink dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-forest/30"
                    />
                  </label>
                  <label className="block text-xs font-medium text-muted dark:text-muted-dark">
                    Years of experience
                    <input
                      type="number"
                      min={0}
                      max={50}
                      step={0.5}
                      value={draft.experience_years ?? ""}
                      onChange={(event) => setDraft({
                        ...draft,
                        experience_years: event.target.value ? Number(event.target.value) : null,
                      })}
                      className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm text-ink dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-forest/30"
                    />
                  </label>
                </div>
                {editError && <p className="text-sm text-red-600 dark:text-red-400" role="alert">{editError}</p>}
                <div className="flex gap-2">
                  <Button type="submit" size="sm" loading={saving}>Save corrections</Button>
                  <Button type="button" size="sm" variant="ghost" disabled={saving} onClick={() => {
                    setEditing(false);
                    setDraft(null);
                    setEditError(null);
                  }}>
                    Cancel
                  </Button>
                </div>
              </form>
            )}
          </Card>

          {/* Matched Jobs */}
          <div className="flex items-center justify-between mb-6">
            <h2 className="font-display text-lg font-semibold text-ink dark:text-ink-dark">
              Best Matching Jobs
            </h2>
            <Button variant="ghost" size="sm" onClick={() => router.push("/jobs")}>
              View all jobs
            </Button>
          </div>

          {matchedJobs.length === 0 ? (
            <Card className="p-12 text-center">
              <p className="text-muted dark:text-muted-dark">
                No matching jobs found. Try discovering more jobs first.
              </p>
            </Card>
          ) : (
            <div className="space-y-3">
              {matchedJobs.map((matched) => (
                <JobCard
                  key={matched.job.id}
                  job={matched.job}
                  showMatchScore
                  matchScore={matched.match_score}
                  matchedSkills={matched.matched_skills}
                />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

/** Turn a failed load into a message that names the real cause. */
function loadFailureMessage(error: unknown): string {
  const base = "We couldn't load your resume details or matches.";
  if (error instanceof TypeError) {
    return `${base} Check your connection and try again.`;
  }
  const detail = error instanceof Error ? error.message : "";
  return detail ? `${base} The server responded: ${detail}.` : `${base} Try again.`;
}
