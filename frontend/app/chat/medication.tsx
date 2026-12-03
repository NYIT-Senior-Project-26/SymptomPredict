import { router } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { api, MedicationChatResponse } from '@/api/client';
import { medicationLabel, sameMedication } from '@/chat/format';
import { useChat } from '@/chat/useChat';
import { Button } from '@/components/Button';
import { ChatPanel, ChatTag, ChatView, chatStyles } from '@/components/chat';
import { useProfile } from '@/state/profile';

const GREETING =
  "Hi! Let's put together a list of the medications you take: prescriptions, " +
  "over-the-counter medicines, vitamins and supplements. What's the first one?";

const SUGGESTIONS = ["I don't take any medications", 'Lisinopril 10 mg every morning', 'Ibuprofen when I need it'];

// Readable names for the backend's missing-field keys
const MISSING: Record<string, string> = { frequency: 'how often', unit: 'dose unit', dosage: 'dose' };

// 4.1 Medication Chatbot: medication intake by conversation (POST /chat/medications)
export default function MedicationChat() {
  const chat = useChat(api.medicationChat, GREETING);
  const { profile, update } = useProfile();
  const [saved, setSaved] = useState(false);
  const result = chat.latest;

  /**
   * Replace profile entries for the same drugs and add the rest. Entries the
   * chat didn't mention are kept. Incomplete ones are saved by name only.
   */
  function save(r: MedicationChatResponse) {
    if (r.medications.length === 0 && r.incomplete.length === 0) {
      // The user confirmed they take nothing
      update({ medications: [] });
      setSaved(true);
      if (router.canGoBack()) router.back();
      return;
    }
    const names = [...r.medications.map((m) => m.name), ...r.incomplete.map((m) => m.name)];
    const kept = profile.medications.filter((entry) => !names.some((n) => sameMedication(entry, n)));
    update({
      medications: [...kept, ...r.medications.map(medicationLabel), ...r.incomplete.map((m) => m.name)],
    });
    setSaved(true);
    if (router.canGoBack()) router.back();
  }

  return (
    <ChatView
      messages={chat.messages}
      loading={chat.loading}
      error={chat.error}
      onSend={(text) => {
        setSaved(false);
        chat.sendText(text);
      }}
      onRetry={chat.retry}
      onRestart={chat.restart}
      full={chat.full}
      placeholder="Tell me about a medication…"
      suggestions={SUGGESTIONS}
      showSuggestions={!chat.started}
      panel={result && <MedicationPanel result={result} saved={saved} onSave={() => save(result)} />}
    />
  );
}

function MedicationPanel({
  result,
  saved,
  onSave,
}: {
  result: MedicationChatResponse;
  saved: boolean;
  onSave: () => void;
}) {
  const { medications, incomplete, ready_for_prediction } = result;
  const empty = medications.length === 0 && incomplete.length === 0;
  if (empty && !ready_for_prediction) return null;

  return (
    <ChatPanel title="Your medications">
      {empty ? (
        <Text style={chatStyles.note}>No medications.</Text>
      ) : (
        <View style={chatStyles.tags}>
          {medications.map((m) => (
            <ChatTag key={m.name} label={medicationLabel(m)} />
          ))}
          {incomplete.map((m) => (
            <ChatTag
              key={m.name}
              label={`${m.name} · needs ${m.missing.map((f) => MISSING[f] ?? f).join(', ')}`}
              pending
            />
          ))}
        </View>
      )}
      {ready_for_prediction && (
        <Button
          label={saved ? 'Saved to your profile' : 'Save to my profile'}
          icon={saved ? 'check' : 'pill'}
          disabled={saved}
          onPress={onSave}
        />
      )}
    </ChatPanel>
  );
}
