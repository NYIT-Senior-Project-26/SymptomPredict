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

/** "10 mg, once daily" / "inhaled, as needed (OTC)" */
export function medicationDetails(m: Medication) {
  const parts = [m.dosage != null && m.unit ? `${m.dosage} ${m.unit}` : '', m.route !== 'oral' ? m.route : '', m.frequency];
  return parts.filter(Boolean).join(', ') + (m.prescribed ? '' : ' (OTC)');
}

/** "Lisinopril 10 mg, once daily" / "Ibuprofen, as needed (OTC)" */
export function medicationLabel(m: Medication) {
  const details = medicationDetails(m);
  return m.dosage != null && m.unit ? `${m.name} ${details}` : `${m.name}, ${details}`;
}
