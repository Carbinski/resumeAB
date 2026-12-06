export const FIELD_IDS = [
  "software",
  "aerospace",
  "biomedical",
  "mechanical",
  "electrical",
  "civil",
  "chemical",
  "computer",
] as const;

export type FieldId = (typeof FIELD_IDS)[number];

export interface FieldDef {
  id: FieldId;
  label: string;
  blurb: string;
}

export const FIELDS: readonly FieldDef[] = [
  {
    id: "software",
    label: "Software engineering",
    blurb: "Building and shipping software.",
  },
  {
    id: "aerospace",
    label: "Aerospace engineering",
    blurb: "Structures, flight systems, guidance, and vehicles.",
  },
  {
    id: "biomedical",
    label: "Biomedical engineering",
    blurb: "Devices, clinical or lab data, and healthcare technology.",
  },
  {
    id: "mechanical",
    label: "Mechanical engineering",
    blurb: "Mechanisms, CAD, manufacturing, and hardware.",
  },
  {
    id: "electrical",
    label: "Electrical engineering",
    blurb: "Circuits, embedded systems, power, and electronics.",
  },
  {
    id: "civil",
    label: "Civil engineering",
    blurb: "Infrastructure, structures, transportation, and construction.",
  },
  {
    id: "chemical",
    label: "Chemical engineering",
    blurb: "Process design, reactions, and production systems.",
  },
  {
    id: "computer",
    label: "Computer engineering",
    blurb: "Hardware, embedded systems, and architecture.",
  },
] as const;

export const FIELD_BY_ID = Object.fromEntries(FIELDS.map((field) => [field.id, field])) as Record<
  FieldId,
  FieldDef
>;

export function isFieldId(value: string | null | undefined): value is FieldId {
  return FIELD_IDS.some((id) => id === value);
}

export function fieldLabel(id: string | null | undefined): string {
  return isFieldId(id) ? FIELD_BY_ID[id].label : "Discipline";
}
