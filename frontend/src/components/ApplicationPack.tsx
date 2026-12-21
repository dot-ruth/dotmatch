"use client";

import { FormEvent, useEffect, useState } from "react";
import { api, type ApplicationPackResponse, type ResumeProfile } from "@/lib/api";
import Button from "@/components/Button";

interface ApplicationPackProps {
  jobId: string;
  jobTitle: string;
}

type DocumentKind = "resume" | "cover-letter";

export default function ApplicationPack({ jobId, jobTitle }: ApplicationPackProps) {
  const [savedProfile, setSavedProfile] = useState<ResumeProfile | null>(null);
  const [resumeText, setResumeText] = useState("");
  const [usingSavedProfile, setUsingSavedProfile] = useState(false);
  const [selectedFilename, setSelectedFilename] = useState("");
  const [profileLoading, setProfileLoading] = useState(true);
  const [extractingFile, setExtractingFile] = useState(false);
  const [profileLoadError, setProfileLoadError] = useState<string | null>(null);
  const [applicantName, setApplicantName] = useState("");
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pack, setPack] = useState<ApplicationPackResponse | null>(null);

  useEffect(() => {
    let cancelled = false;
    api.getResumeProfile()
      .then((profile) => {
        if (cancelled) return;
        setSavedProfile(profile);
        if (profile) {
          setResumeText(profile.raw_text);
          setUsingSavedProfile(true);
        }
      })
      .catch((reason) => {
        if (!cancelled) {
          setProfileLoadError(reason instanceof Error ? reason.message : "Could not load the saved CV.");
        }
      })
      .finally(() => {
        if (!cancelled) setProfileLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function extractFile(file: File | undefined) {
    if (!file) return;
    setExtractingFile(true);
    setError(null);
    setPack(null);
    setConsent(false);
    try {
      const extracted = await api.extractResumeText(file);
      setResumeText(extracted.raw_text);
      setSelectedFilename(file.name);
      setUsingSavedProfile(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not extract text from this CV.");
    } finally {
      setExtractingFile(false);
    }
  }

  function restoreSavedProfile() {
    if (!savedProfile) return;
    setResumeText(savedProfile.raw_text);
    setSelectedFilename("");
    setUsingSavedProfile(true);
    setConsent(false);
    setPack(null);
    setError(null);
  }

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!resumeText.trim() || !consent || loading || extractingFile || profileLoading) return;
    setLoading(true);
    setError(null);
    setPack(null);
    try {
      const result = await api.generateApplicationPack(jobId, resumeText, applicantName, consent);
      setPack(result);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not generate these documents.");
    } finally {
      setLoading(false);
    }
  }

  function documentFileStem() {
    const title = jobTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    return `dotmatch-${title || "application"}`;
  }

  function downloadPdf(kind: DocumentKind) {
    if (!pack) return;
    const encoded = kind === "resume" ? pack.resume_pdf_base64 : pack.cover_letter_pdf_base64;
    const bytes = Uint8Array.from(window.atob(encoded), (character) => character.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${documentFileStem()}-${kind === "resume" ? "resume" : "cover-letter"}.pdf`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function downloadLatexSource(kind: DocumentKind) {
    if (!pack) return;
    const content = kind === "resume" ? pack.resume_latex : pack.cover_letter_latex;
    const url = URL.createObjectURL(new Blob([content], { type: "application/x-tex;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${documentFileStem()}-${kind === "resume" ? "resume" : "cover-letter"}.tex`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <section className="mt-5 pt-4 border-t border-border dark:border-border-dark" aria-labelledby="application-pack-title">
      <div className="mb-3">
        <h3 id="application-pack-title" className="text-sm font-semibold text-ink dark:text-ink-dark">
          Tailor your CV and cover letter
        </h3>
        <p className="mt-1 text-xs leading-relaxed text-subtle dark:text-subtle-dark">
          Generate compiled, single-column PDFs from editable LaTeX. Review and correct the CV text
          before generation; ATS compatibility cannot be guaranteed.
        </p>
      </div>

      <form onSubmit={generate} className="space-y-3">
        {profileLoading ? (
          <p className="text-xs text-muted dark:text-muted-dark" role="status">Checking for a saved CV…</p>
        ) : usingSavedProfile && savedProfile ? (
          <p className="text-xs text-muted dark:text-muted-dark">
            Using saved CV: <span className="font-medium">{savedProfile.filename}</span>. Resume profiles
            are shared by users of this backend.
          </p>
        ) : selectedFilename ? (
          <p className="text-xs text-muted dark:text-muted-dark">Extracted from {selectedFilename}; not saved to your profile.</p>
        ) : profileLoadError ? (
          <p className="text-xs text-ember dark:text-ember" role="status">
            Could not load the saved CV ({profileLoadError}). Choose a file or paste CV text below.
          </p>
        ) : (
          <p className="text-xs text-muted dark:text-muted-dark">
            No saved CV found. Choose a file or paste CV text below.
          </p>
        )}

        <label className="block text-xs font-medium text-muted dark:text-muted-dark">
          {savedProfile ? "Use a different CV (optional)" : "Extract text from a CV (optional)"}
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            disabled={profileLoading || extractingFile || loading}
            onChange={(event) => void extractFile(event.currentTarget.files?.[0])}
            className="mt-1.5 block w-full text-xs text-muted file:mr-3 file:rounded-md file:border file:border-border file:bg-surface dark:file:bg-surface-dark file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-ink dark:file:text-ink-dark"
          />
        </label>

        {savedProfile && !usingSavedProfile && (
          <Button type="button" size="sm" variant="ghost" onClick={restoreSavedProfile}>
            Use saved CV
          </Button>
        )}

        <label className="block text-xs font-medium text-muted dark:text-muted-dark">
          Review and edit the extracted CV text
          <textarea
            value={resumeText}
            onChange={(event) => {
              setResumeText(event.target.value);
              setConsent(false);
              setPack(null);
            }}
            maxLength={30000}
            rows={10}
            required
            disabled={profileLoading || extractingFile || loading}
            placeholder="Choose a CV file to extract its text, or paste your CV here."
            className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm leading-relaxed text-ink dark:text-ink-dark placeholder:text-subtle focus:outline-none focus:ring-2 focus:ring-forest/30"
          />
        </label>
        {extractingFile && <p className="text-xs text-muted dark:text-muted-dark" role="status">Extracting CV text…</p>}
        <p className="text-xs leading-relaxed text-subtle dark:text-subtle-dark">
          This exact text is used for generation. Correct extraction mistakes here first; scanned PDFs
          may need OCR before their text can be read.
        </p>
        <p className="text-xs text-subtle dark:text-subtle-dark">
          Edits here apply only to this generation. Save lasting corrections from My Resume.
        </p>

        <label className="block text-xs font-medium text-muted dark:text-muted-dark">
          Name for the documents (optional)
          <input
            type="text"
            maxLength={120}
            value={applicantName}
            onChange={(event) => setApplicantName(event.target.value)}
            placeholder="Use the name from my resume"
            className="mt-1.5 block w-full rounded-lg border border-border dark:border-border-dark bg-surface dark:bg-surface-dark px-3 py-2 text-sm text-ink dark:text-ink-dark placeholder:text-subtle focus:outline-none focus:ring-2 focus:ring-forest/30"
          />
        </label>

        <label className="flex items-start gap-2.5 text-xs leading-relaxed text-muted dark:text-muted-dark">
          <input
            type="checkbox"
            checked={consent}
            onChange={(event) => setConsent(event.target.checked)}
            required
            className="mt-0.5 h-4 w-4 shrink-0 accent-forest focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
          />
          <span>
            I agree to send the CV text shown above and this public job posting to Google Gemini API
            to generate these documents. Google&apos;s data terms apply; one-time file extracts are
            not saved by the generator.
          </span>
        </label>

        <Button type="submit" size="sm" loading={loading} disabled={!resumeText.trim() || !consent || extractingFile || profileLoading}>
          Generate with Gemini
        </Button>
      </form>

      {error && (
        <p className="mt-3 text-xs text-red-600 dark:text-red-400" role="alert">
          {error}
        </p>
      )}

      {pack && (
        <div className="mt-4" aria-live="polite">
          <p className="text-xs leading-relaxed text-subtle dark:text-subtle-dark">
            {pack.review_note}
          </p>
          {pack.matched_job_skills.length > 0 && (
            <p className="mt-2 text-xs text-muted dark:text-muted-dark">
              Present in your resume: {pack.matched_job_skills.join(", ")}
            </p>
          )}
          {pack.unmatched_job_skills.length > 0 && (
            <p className="mt-1 text-xs text-muted dark:text-muted-dark">
              Not found in your resume; not added: {pack.unmatched_job_skills.join(", ")}
            </p>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" onClick={() => downloadPdf("resume")}>
              Download CV PDF
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => downloadPdf("cover-letter")}>
              Download cover letter PDF
            </Button>
          </div>
          <details className="mt-3 text-xs text-subtle dark:text-subtle-dark">
            <summary className="cursor-pointer rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-forest">
              Optional: download editable LaTeX source
            </summary>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button type="button" size="sm" variant="ghost" onClick={() => downloadLatexSource("resume")}>
                CV .tex
              </Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => downloadLatexSource("cover-letter")}>
                Cover letter .tex
              </Button>
            </div>
          </details>
        </div>
      )}
    </section>
  );
}
