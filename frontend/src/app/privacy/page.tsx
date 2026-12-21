import LegalPage, { LegalSection } from "@/components/LegalPage";

export default function PrivacyPage() {
  return (
    <LegalPage eyebrow="Last updated · 2026" title="Privacy Policy">
      <LegalSection title="No accounts, no tracking">
        DotMatch has no sign-ups and runs no analytics or advertising trackers.
        Browsing and searching the job board does not identify you in any way.
      </LegalSection>
      <LegalSection title="Resume matching">
        The resume-matching feature stores an extracted resume profile in the backend
        process and its configured JSON snapshot. DotMatch currently has no accounts,
        so do not upload a resume to a backend instance shared with other people. The
        server operator controls snapshot retention and deletion.
      </LegalSection>
      <LegalSection title="AI-generated application documents">
        If you choose to generate a tailored CV and cover letter, DotMatch sends the
        reviewed CV text and the selected public job posting to Google Gemini API.
        Generation requires your explicit consent. The CV text can come from the saved
        resume profile or a one-time file extraction. One-time extracts are not saved;
        changes to the saved profile are persisted only when you save them. This
        generator does not persist generated documents. Google&apos;s applicable API
        terms and data handling policies apply. Review every generated claim before use.
      </LegalSection>
      <LegalSection title="Third-party links">
        Apply links take you to external employer and job-board sites, which have their
        own privacy policies. We are not responsible for their practices.
      </LegalSection>
    </LegalPage>
  );
}

