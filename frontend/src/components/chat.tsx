import { ReactNode, useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  ScrollViewInstance,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { ChatMessage } from '@/api/client';
import { MAX_CHARS } from '@/chat/useChat';
import { colors, fonts } from '@/theme';
import { Icon } from './Icon';

// Height of HeaderBack's bar; the keyboard offset must clear the header
const HEADER_BAR = 56;

interface Props {
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  onSend: (text: string) => void;
  onRetry: () => void;
  onRestart: () => void;
  /** No room left for another message (backend limit). */
  full: boolean;
  placeholder: string;
  /** Tappable starters, shown until the user sends their first message. */
  suggestions?: string[];
  showSuggestions?: boolean;
  /** Status cards and actions shown between the conversation and the input. */
  panel?: ReactNode;
}

/** Shared layout for the symptom (4.2) and medication (4.1) chatbots. */
export function ChatView({
  messages,
  loading,
  error,
  onSend,
  onRetry,
  onRestart,
  full,
  placeholder,
  suggestions = [],
  showSuggestions = false,
  panel,
}: Props) {
  const insets = useSafeAreaInsets();
  const scroll = useRef<ScrollViewInstance>(null);
  const [text, setText] = useState('');

  function submit(value = text) {
    if (!value.trim() || loading) return;
    onSend(value);
    setText('');
  }

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <KeyboardAvoidingView
        style={styles.safe}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={insets.top + HEADER_BAR}
      >
        <ScrollView
          ref={scroll}
          contentContainerStyle={styles.thread}
          keyboardShouldPersistTaps="handled"
          onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: true })}
        >
          {messages.map((m, i) => (
            <Bubble key={i} message={m} />
          ))}

          {loading && (
            <View style={[styles.bubble, styles.assistant, styles.typing]} accessibilityLabel="Assistant is typing">
              <ActivityIndicator size="small" color={colors.brandPrimary} />
            </View>
          )}

          {error && (
            <View style={styles.error}>
              <Text style={styles.errorText}>Couldn’t reach the assistant. {error}</Text>
              <Pressable accessibilityRole="button" onPress={onRetry} hitSlop={8}>
                <Text style={styles.link}>Try again</Text>
              </Pressable>
            </View>
          )}

          {showSuggestions && (
            <View style={styles.suggestions}>
              {suggestions.map((s) => (
                <Pressable
                  key={s}
                  accessibilityRole="button"
                  onPress={() => submit(s)}
                  style={({ pressed }) => [styles.suggestion, pressed && styles.pressed]}
                >
                  <Text style={styles.suggestionText}>{s}</Text>
                </Pressable>
              ))}
            </View>
          )}
        </ScrollView>

        {panel}

        {full ? (
          <View style={styles.full}>
            <Text style={styles.fullText}>This conversation has reached its length limit.</Text>
            <Pressable accessibilityRole="button" onPress={onRestart} hitSlop={8}>
              <Text style={styles.link}>Start over</Text>
            </Pressable>
          </View>
        ) : (
          <View style={styles.inputBar}>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder={placeholder}
              placeholderTextColor={colors.textSecondary}
              multiline
              maxLength={MAX_CHARS}
              accessibilityLabel={placeholder}
            />
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Send"
              accessibilityState={{ disabled: !text.trim() || loading }}
              disabled={!text.trim() || loading}
              onPress={() => submit()}
              style={[styles.send, (!text.trim() || loading) && styles.sendDisabled]}
            >
              <Icon name="chevron-right" size={20} color={colors.textOnPrimary} />
            </Pressable>
          </View>
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function Bubble({ message }: { message: ChatMessage }) {
  const mine = message.role === 'user';
  return (
    <View style={[styles.bubble, mine ? styles.user : styles.assistant]}>
      <Text style={[styles.bubbleText, mine && styles.userText]}>{message.content}</Text>
    </View>
  );
}

/** Bordered card for the "what I've noted" summaries under the thread. */
export function ChatPanel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.panel}>
      <Text style={styles.panelTitle}>{title}</Text>
      {children}
    </View>
  );
}

/** Small pill for one collected item; `pending` marks something still missing. */
export function ChatTag({ label, pending }: { label: string; pending?: boolean }) {
  return (
    <View style={[styles.tag, pending && styles.tagPending]}>
      <Text style={[styles.tagText, pending && styles.tagTextPending]}>{label}</Text>
    </View>
  );
}

export const chatStyles = StyleSheet.create({
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  note: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.textSecondary },
});

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bgSurface },
  thread: { padding: 16, gap: 10 },
  bubble: { maxWidth: '82%', borderRadius: 16, paddingHorizontal: 14, paddingVertical: 10 },
  assistant: { alignSelf: 'flex-start', backgroundColor: colors.brandPrimaryLight, borderBottomLeftRadius: 4 },
  user: { alignSelf: 'flex-end', backgroundColor: colors.brandPrimary, borderBottomRightRadius: 4 },
  typing: { paddingHorizontal: 18 },
  bubbleText: { fontFamily: fonts.regular, fontSize: 15, lineHeight: 21, color: colors.textPrimary },
  userText: { color: colors.textOnPrimary },
  error: {
    gap: 6,
    padding: 12,
    borderRadius: 10,
    backgroundColor: colors.triageRedBg,
  },
  errorText: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.triageRed },
  link: { fontFamily: fonts.semibold, fontSize: 14, color: colors.brandPrimary },
  suggestions: { gap: 8, marginTop: 4 },
  suggestion: {
    alignSelf: 'flex-end',
    paddingHorizontal: 14,
    paddingVertical: 9,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
    backgroundColor: colors.bgSurface,
  },
  suggestionText: { fontFamily: fonts.medium, fontSize: 14, color: colors.brandPrimary },
  pressed: { opacity: 0.7 },
  panel: {
    gap: 10,
    marginHorizontal: 16,
    marginBottom: 10,
    padding: 14,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.borderDefault,
    backgroundColor: colors.bgSurface,
  },
  panelTitle: { fontFamily: fonts.semibold, fontSize: 14, color: colors.textPrimary },
  tag: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 12,
    backgroundColor: colors.brandPrimaryLight,
  },
  tagPending: { backgroundColor: colors.triageYellowBg },
  tagText: { fontFamily: fonts.medium, fontSize: 13, color: colors.brandPrimary },
  tagTextPending: { color: colors.triageYellow },
  full: { alignItems: 'center', gap: 6, padding: 16, borderTopWidth: 1, borderTopColor: colors.borderDefault },
  fullText: { fontFamily: fonts.regular, fontSize: 13, color: colors.textSecondary },
  inputBar: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 8,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderTopWidth: 1,
    borderTopColor: colors.borderDefault,
  },
  input: {
    flex: 1,
    maxHeight: 120,
    paddingHorizontal: 14,
    paddingTop: 10,
    paddingBottom: 10,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: colors.borderDefault,
    fontFamily: fonts.regular,
    fontSize: 15,
    color: colors.textPrimary,
  },
  send: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.brandPrimary,
  },
  sendDisabled: { opacity: 0.4 },
});
