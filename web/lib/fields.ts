export const FIELD_IDS = [
  "software",
  "aerospace",
  "biomedical",
  "mechanical",
  "electrical",
  "civil",
  "chemical",
  "computer",
  "finance",
  "consulting",
] as const;

export type FieldId = (typeof FIELD_IDS)[number];

export interface FieldDef {
  id: FieldId;
  label: string;
  blurb: string;
  /** Point color on the friends chart. Distinct on cream, one per major. */
  color: string;
}

export const FIELDS: readonly FieldDef[] = [
  {
    id: "software",
    label: "Software engineering",
    blurb: "Building and shipping software.",
    color: "#BC7767",
  },
  {
    id: "aerospace",
    label: "Aerospace engineering",
    blurb: "Structures, flight systems, guidance, and vehicles.",
    color: "#3D4F7C",
  },
  {
    id: "biomedical",
    label: "Biomedical engineering",
    blurb: "Devices, clinical or lab data, and healthcare technology.",
    color: "#8A4D6A",
  },
  {
    id: "mechanical",
    label: "Mechanical engineering",
    blurb: "Mechanisms, CAD, manufacturing, and hardware.",
    color: "#8A6232",
  },
  {
    id: "electrical",
    label: "Electrical engineering",
    blurb: "Circuits, embedded systems, power, and electronics.",
    color: "#2F6F8F",
  },
  {
    id: "civil",
    label: "Civil engineering",
    blurb: "Infrastructure, structures, transportation, and construction.",
    color: "#4F6B45",
  },
  {
    id: "chemical",
    label: "Chemical engineering",
    blurb: "Process design, reactions, and production systems.",
    color: "#C47B2B",
  },
  {
    id: "computer",
    label: "Computer engineering",
    blurb: "Hardware, embedded systems, and architecture.",
    color: "#8C4A3A",
  },
  {
    id: "finance",
    label: "Finance",
    blurb: "Markets, accounting, banking, and analysis.",
    color: "#1F6B5A",
  },
  {
    id: "consulting",
    label: "Consulting",
    blurb: "Client work, strategy, and structured problem solving.",
    color: "#5C4D8A",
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
  return isFieldId(id) ? FIELD_BY_ID[id].label : "Major";
}
