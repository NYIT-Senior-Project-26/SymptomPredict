import { Image } from 'expo-image';
import { Fragment, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { Chip } from '@/components/Chip';
import { Icon } from '@/components/Icon';
import {
  InlineQuestion,
  IntakeFooter,
  IntakeLayout,
  SectionLabel,
  Subtitle,
  Title,
  useIntakeNext,
} from '@/intake/components';
import {
  afterStageOne,
  answerValues,
  BODY_AREAS,
  BodySide,
  Box,
  FollowUpQuestion,
  GENERAL,
  getAreaQuestions,
  getBodyAreas,
  getBodyMapQuestions,
  hasComplaint,
} from '@/intake/content';
import { useIntake } from '@/intake/state';
import { colors, fonts } from '@/theme';

const SIDES: { id: BodySide; label: string }[] = [
  { id: 'front', label: 'Front' },
  { id: 'back', label: 'Back' },
];

// 2.3 Intake · Stage 1 Body map. Several areas can be picked. The general questions (fever,
// chest pain or breathing, injury), then each area's symptoms and follow-up questions, are
// listed at the bottom instead of on separate 2.4 screens.
export default function BodyMap() {
  const { answers, toggleArea, toggleSymptom } = useIntake();
  const { next } = useIntakeNext();
  const [side, setSide] = useState<BodySide>('front');
  const areas = getBodyAreas(answers.bodyAreas);
  const questions = getBodyMapQuestions(answers);
  const unanswered = questions.filter((q) => answerValues(answers.followUps[q.id]).length === 0).length;
  const canContinue = hasComplaint(answers) && unanswered === 0;
  // Numbered across all areas.
  const renderQuestion = (q: FollowUpQuestion) => (
    <InlineQuestion key={q.id} question={q} number={questions.findIndex((other) => other.id === q.id) + 1} />
  );

  return (
    <IntakeLayout
      step={1}
      gap={16}
      footer={
        <IntakeFooter label="Continue" disabled={!canContinue} onPress={() => next(afterStageOne(answers))} />
      }
    >
      <Title>Where does it hurt?</Title>
      <Subtitle>Tap every area that hurts. Tap again to remove it. Toggle to see the back.</Subtitle>

      <View style={styles.toggle} accessibilityRole="tablist">
        {SIDES.map((s) => {
          const active = s.id === side;
          return (
            <Pressable
              key={s.id}
              accessibilityRole="tab"
              accessibilityState={{ selected: active }}
              onPress={() => setSide(s.id)}
              style={[styles.segment, active && styles.segmentActive]}
            >
              <Text style={active ? styles.segmentTextActive : styles.segmentText}>{s.label}</Text>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.mapCard}>
        <View style={styles.figure}>
          <Image source={require('../../assets/images/body-figure.png')} style={StyleSheet.absoluteFill} />
          {/* The image shows both figures; dim the one that isn't active. */}
          <View pointerEvents="none" style={[styles.dim, side === 'front' ? styles.dimRight : styles.dimLeft]} />
          {BODY_AREAS.flatMap((a) => {
            const selected = answers.bodyAreas.includes(a.id);
            return (a.boxes[side] ?? []).map((box, i) => (
              <Pressable
                key={`${a.id}-${i}`}
                // An area with two boxes (both arms) is one control for screen readers.
                accessible={i === 0}
                aria-hidden={i > 0}
                accessibilityRole="checkbox"
                accessibilityLabel={a.label}
                accessibilityState={{ checked: selected }}
                onPress={() => toggleArea(a.id)}
                style={[styles.region, toPercent(box), selected && styles.regionSelected]}
              />
            ));
          })}
        </View>
      </View>

      <View style={styles.selectedRow}>
        <Text style={styles.selectedLabel}>Selected areas:</Text>
        {areas.length === 0 && <Text style={styles.selectedLabel}>none yet</Text>}
        {areas.map((a) => (
          <Pressable
            key={a.id}
            accessibilityRole="button"
            accessibilityLabel={`Remove ${a.label}`}
            hitSlop={4}
            onPress={() => toggleArea(a.id)}
            style={styles.pill}
          >
            <Text style={styles.pillText}>{a.label}</Text>
            <Icon name="close" size={12} color={colors.triageGreen} />
          </Pressable>
        ))}
      </View>

      {questions.filter((q) => GENERAL.includes(q)).map(renderQuestion)}

      {areas.map((a) => (
        <Fragment key={a.id}>
          <SectionLabel>{a.label} symptoms</SectionLabel>
          <View style={styles.chips}>
            {a.symptoms.map((s) => (
              <Chip
                key={s}
                label={s}
                selected={answers.symptoms.includes(s)}
                onPress={() => toggleSymptom(s, true)}
              />
            ))}
          </View>
          <SectionLabel>A few questions about your {a.label.toLowerCase()}</SectionLabel>
          {getAreaQuestions(a.id, answers).map(renderQuestion)}
        </Fragment>
      ))}

      {unanswered > 0 && (
        <Text style={styles.remaining}>
          Answer {unanswered === 1 ? 'the last question' : `${unanswered} more questions`} to continue.
        </Text>
      )}
    </IntakeLayout>
  );
}

function toPercent(box: Box) {
  return {
    left: `${box.x * 100}%`,
    top: `${box.y * 100}%`,
    width: `${box.w * 100}%`,
    height: `${box.h * 100}%`,
  } as const;
}

const styles = StyleSheet.create({
  toggle: { flexDirection: 'row', padding: 4, borderRadius: 10, backgroundColor: colors.borderDefault },
  segment: { flex: 1, alignItems: 'center', paddingVertical: 8, borderRadius: 8 },
  segmentActive: { backgroundColor: colors.bgSurface },
  segmentText: { fontFamily: fonts.medium, fontSize: 14, color: colors.textSecondary },
  segmentTextActive: { fontFamily: fonts.semibold, fontSize: 14, color: colors.textPrimary },
  mapCard: {
    alignItems: 'center',
    padding: 12,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.borderDefault,
    backgroundColor: colors.bgSurface,
  },
  figure: { width: '100%', maxWidth: 300, aspectRatio: 1 },
  dim: { position: 'absolute', top: 0, bottom: 0, width: '50%', backgroundColor: 'rgba(255,255,255,0.6)' },
  dimLeft: { left: 0 },
  dimRight: { right: 0 },
  // The faint outline shows where to tap.
  region: { position: 'absolute', borderRadius: 8, borderWidth: 1, borderColor: colors.brandPrimaryTint },
  regionSelected: { borderColor: colors.brandPrimary, backgroundColor: colors.brandPrimaryTint },
  selectedRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
  selectedLabel: { fontFamily: fonts.regular, fontSize: 14, color: colors.textSecondary },
  pill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 12,
    backgroundColor: colors.triageGreenBg,
  },
  pillText: { fontFamily: fonts.semibold, fontSize: 12, color: colors.triageGreen },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  remaining: { fontFamily: fonts.regular, fontSize: 13, color: colors.textSecondary, textAlign: 'center' },
});
