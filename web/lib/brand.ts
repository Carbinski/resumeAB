export const BRAND = {
  name: "Ladder",
  tagline: "Know where your resume really stands.",
  description:
    "Upload your resume, see its ELO rating over time, rate it for the role you want, and A/B test every change.",
} as const;

export const ACCEPTED_FORMATS = [".pdf", ".docx", ".tex", ".txt"] as const;

/** Matches `MAX_UPLOAD_MB` in resume_ab/api.py. */
export const MAX_UPLOAD_MB = 20;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1_000_000;
export const TOO_BIG_MESSAGE = `Résumé files need to be under ${MAX_UPLOAD_MB} MB.`;
