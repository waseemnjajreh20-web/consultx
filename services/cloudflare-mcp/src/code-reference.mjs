import { z } from "zod";

export const codeReferenceSchema = z.strictObject({
  document: z.string().regex(/^(?:SBC|NFPA) [0-9]{1,4}[A-Z]?$/),
  edition: z.string().regex(/^[0-9]{4}$/),
  section: z.string().regex(/^[A-Za-z0-9][A-Za-z0-9.()\-]{0,39}$/)
});

const referenceRecord = codeReferenceSchema.extend({
  verification_status: z.literal("VERIFIED_PRIMARY"),
  pdf_page: z.number().int().positive(),
  source_sha256: z.string().regex(/^[a-fA-F0-9]{64}$/),
  source_locator: z.string().trim().min(1).max(300)
});

export async function getCodeReference(store, requested) {
  if (!requested) return { status: "NOT_REQUESTED" };
  if (!store) return { status: "SOURCE_UNAVAILABLE", requested };

  try {
    const { document, edition, section } = requested;
    const entry = await store.get(JSON.stringify([document, edition, section]), "json");
    if (entry === null) return { status: "NO_VERIFIED_MATCH", requested };

    const record = referenceRecord.safeParse(entry);
    if (!record.success || record.data.document !== document ||
        record.data.edition !== edition || record.data.section !== section) {
      return { status: "NO_VERIFIED_MATCH", requested };
    }
    return { status: "VERIFIED_REFERENCE_LOCATED", evidence: record.data };
  } catch {
    return { status: "SOURCE_UNAVAILABLE", requested };
  }
}
