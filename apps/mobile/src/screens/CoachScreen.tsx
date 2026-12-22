import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TextInput,
  TouchableOpacity,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors } from '../theme/colors';
import type { OverviewResponse } from '../types';
import { chatWithCoach, runAIAnalysis } from '../services/vitalxApi';

interface CoachScreenProps {
  overview: OverviewResponse | null;
  apiUrl: string;
}

interface Message {
  role: 'user' | 'assistant';
  text: string;
  provider?: string;
  highlights?: string[];
}

export function CoachScreen({ overview, apiUrl }: CoachScreenProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (overview?.insight) {
      setMessages([
        {
          role: 'assistant',
          text: overview.insight.summary,
          provider: overview.insight.provider,
        },
      ]);
    }
  }, [overview?.insight]);

  const handleRefreshBrief = async () => {
    setBusy(true);
    try {
      const result = await runAIAnalysis(apiUrl);
      setMessages([
        {
          role: 'assistant',
          text: result.insight.summary,
          provider: result.insight.provider,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error: ${err.message}`, provider: 'system' },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const handleSend = async (question: string) => {
    if (!question.trim()) return;
    setMessages((prev) => [...prev, { role: 'user', text: question }]);
    setInput('');
    setBusy(true);
    try {
      const result = await chatWithCoach(apiUrl, question);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: result.answer,
          provider: result.provider,
          highlights: result.highlights,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error: ${err.message}`, provider: 'system' },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const suggestions = [
    'Should I lift heavy or do Zone 2 cardio today?',
    'How are my calories matching my load?',
    'How is my sleep affecting my RHR?',
    'Is my weight dropping too fast?',
  ];

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.container}>
        <View style={styles.header}>
          <Text style={styles.headerTitle}>AI Coach</Text>
          <TouchableOpacity onPress={handleRefreshBrief} disabled={busy} style={styles.refreshBtn}>
            <Ionicons name="refresh" size={18} color={colors.text} />
            <Text style={styles.refreshText}>Refresh Brief</Text>
          </TouchableOpacity>
        </View>

        <ScrollView contentContainerStyle={styles.messagesContainer}>
          {messages.map((msg, idx) => (
            <View
              key={idx}
              style={[
                styles.messageBubble,
                msg.role === 'user' ? styles.userBubble : styles.assistantBubble,
              ]}
            >
              <Text style={[styles.messageText, msg.role === 'user' && { color: colors.obsidian }]}>
                {msg.text}
              </Text>
              {msg.provider && (
                <Text style={[styles.provider, msg.role === 'user' && { color: colors.dim }]}>
                  — {msg.provider}
                </Text>
              )}
              {msg.highlights && msg.highlights.length > 0 && (
                <View style={{ marginTop: 8 }}>
                  {msg.highlights.map((h, i) => (
                    <Text key={i} style={styles.highlight}>
                      • {h}
                    </Text>
                  ))}
                </View>
              )}
            </View>
          ))}
          {busy && (
            <View style={[styles.messageBubble, styles.assistantBubble]}>
              <ActivityIndicator color={colors.pulse} />
              <Text style={[styles.messageText, { marginTop: 8 }]}>Thinking...</Text>
            </View>
          )}
        </ScrollView>

        <View style={styles.inputArea}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.suggestions}>
            {suggestions.map((s, idx) => (
              <TouchableOpacity key={idx} onPress={() => handleSend(s)} style={styles.suggestionChip}>
                <Text style={styles.suggestionText}>{s}</Text>
              </TouchableOpacity>
            ))}
          </ScrollView>
          <View style={styles.inputRow}>
            <TextInput
              value={input}
              onChangeText={setInput}
              placeholder="Ask your coach..."
              placeholderTextColor={colors.dim}
              style={styles.input}
              multiline
              maxLength={500}
            />
            <TouchableOpacity onPress={() => handleSend(input)} disabled={busy || !input.trim()} style={styles.sendBtn}>
              <Ionicons name="send" size={20} color={input.trim() ? colors.pulse : colors.dim} />
            </TouchableOpacity>
          </View>
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.obsidian },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 18,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  headerTitle: { fontSize: 18, fontWeight: '800', color: colors.text },
  refreshBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: colors.surface,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 10,
  },
  refreshText: { fontSize: 12, fontWeight: '600', color: colors.text },
  messagesContainer: { padding: 18, paddingBottom: 100, gap: 12 },
  messageBubble: {
    maxWidth: '80%',
    padding: 14,
    borderRadius: 16,
  },
  userBubble: { alignSelf: 'flex-end', backgroundColor: colors.pulse },
  assistantBubble: { alignSelf: 'flex-start', backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  messageText: { fontSize: 14, lineHeight: 20, color: colors.text },
  provider: { fontSize: 10, color: colors.muted, marginTop: 6, fontStyle: 'italic' },
  highlight: { fontSize: 12, color: colors.cyan, marginTop: 4 },
  inputArea: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    backgroundColor: colors.surface,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingVertical: 10,
    paddingHorizontal: 18,
  },
  suggestions: { marginBottom: 10 },
  suggestionChip: {
    backgroundColor: colors.surfaceElevated,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 20,
    marginRight: 8,
  },
  suggestionText: { fontSize: 12, color: colors.text },
  inputRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  input: {
    flex: 1,
    backgroundColor: colors.obsidian,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    color: colors.text,
    fontSize: 14,
    maxHeight: 100,
  },
  sendBtn: {
    width: 44,
    height: 44,
    backgroundColor: colors.surfaceElevated,
    borderRadius: 22,
    justifyContent: 'center',
    alignItems: 'center',
  },
});
