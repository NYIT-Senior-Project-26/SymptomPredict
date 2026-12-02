import { Medication } from '../api/client';

/** "skin_rash" -> "Skin rash" */
export function symptomLabel(name: string) {
  const words = name.replace(/_+/g, ' ').trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Maps the highest 1-10 rating onto the intake's mild / moderate / severe scale. */
export function overallSeverity(ratings: number[]): 'mild' | 'moderate' | 'severe' {
  const worst = Math.max(...ratings);
  if (worst >= 7) return 'severe';
  if (worst >= 4) return 'moderate';
  return 'mild';
}

/** "Lisinopril 10 mg, once daily" / "Ibuprofen, as needed (OTC)" */
export function medicationLabel(m: Medication) {
  const dose = m.dosage != null && m.unit ? ` ${m.dosage} ${m.unit}` : '';
  const route = m.route !== 'oral' ? `, ${m.route}` : '';
  const otc = m.prescribed ? '' : ' (OTC)';
  return `${m.name}${dose}${route}, ${m.frequency}${otc}`;
}

/** The profile's medication entries start with the drug name (see app/setup/medications.tsx). */
export function sameMedication(entry: string, name: string) {
  const a = entry.trim().toLowerCase();
  const b = name.trim().toLowerCase();
  return a === b || a.startsWith(`${b} `) || a.startsWith(`${b},`);
}
