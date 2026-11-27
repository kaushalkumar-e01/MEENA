'use client';

import React, { useState, useRef, useEffect } from 'react';
import { Sidebar } from '@/components/chat/Sidebar';
import { ChatHeader } from '@/components/chat/ChatHeader';
import { MessageBubble } from '@/components/chat/MessageBubble';
import { Composer } from '@/components/chat/Composer';
import { LandingScreen } from '@/components/chat/LandingScreen';
import { SettingsModal } from '@/components/modals/SettingsModal';
import { ShareModal } from '@/components/modals/ShareModal';
import { ProfileModal } from '@/components/modals/ProfileModal';
import { UpgradeModal } from '@/components/modals/UpgradeModal';
import { AuthModal } from '@/components/modals/AuthModal';
import { useMeenaStore } from '@/stores/meenaStore';
import { authService } from '@/lib/auth';
import { Message } from '@/types';
import { ShieldAlert } from 'lucide-react';

export default function Home() {
  const {
    conversations,
    activeConversationId,
    messages,
    addMessage,
    updateLastMessage,
    createNewConversation,
    activeModal,
    setActiveModal,
    preferences,
    isTemporaryMode,
    temporaryMessages,
    addTemporaryMessage,
    updateLastTemporaryMessage,
    currentUser,
    setCurrentUser
  } = useMeenaStore();

  const [isGenerating, setIsGenerating] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Check auth session on startup
  useEffect(() => {
    const session = authService.getSession();
    if (session.user) {
      setCurrentUser(session.user);
    } else {
      // Prompt sign in for first-time visitors as requested
      setActiveModal('auth');
    }
  }, []);

  // Display temporary messages when in temporary mode; otherwise display active conversation messages
  const activeMessages = isTemporaryMode
    ? temporaryMessages
    : (activeConversationId ? (messages[activeConversationId] || []) : []);

  const isLandingScreen = !isTemporaryMode && (!activeConversationId || activeMessages.length === 0);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [activeMessages]);

  const handleSendMessage = async (text: string, attachments: File[]) => {
    if (isGenerating || (!text.trim() && attachments.length === 0)) return;

    let targetConvId = activeConversationId;
    if (!isTemporaryMode && !targetConvId) {
      const trimmed = text.trim();
      const generatedTitle = trimmed.length > 36 ? trimmed.substring(0, 36).trim() + '...' : trimmed;
      targetConvId = createNewConversation(generatedTitle || 'New Conversation');
    }

    // 1. Construct user message
    const userMessage: Message = {
      id: `msg-${Date.now()}`,
      role: 'user',
      content: text,
      createdAt: new Date().toISOString(),
    };

    if (isTemporaryMode) {
      addTemporaryMessage(userMessage);
    } else if (targetConvId) {
      addMessage(targetConvId, userMessage);
    }

    // 2. Add assistant placeholder for token streaming
    const assistantMessageId = `msg-reply-${Date.now()}`;
    const assistantPlaceholder: Message = {
      id: assistantMessageId,
      role: 'assistant',
      content: '',
      createdAt: new Date().toISOString(),
      isStreaming: true,
    };

    if (isTemporaryMode) {
      addTemporaryMessage(assistantPlaceholder);
    } else if (targetConvId) {
      addMessage(targetConvId, assistantPlaceholder);
    }

    setIsGenerating(true);

    // 3. Initiate SSE Streaming Request with user details & context
    try {
      abortControllerRef.current = new AbortController();
      const currentStreamHistory = isTemporaryMode
        ? [...temporaryMessages, userMessage]
        : [...(targetConvId && messages[targetConvId] ? messages[targetConvId] : []), userMessage];

      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: currentStreamHistory,
          model: preferences.intelligenceMode === 'detailed' ? 'gemini-2.5-pro' : 'gemini-2.0-flash',
          customInstructions: preferences.customInstructions,
          userName: currentUser?.name || 'Friend',
          isTemporary: isTemporaryMode
        }),
        signal: abortControllerRef.current.signal,
      });

      if (!res.ok) {
        throw new Error('Failed to generate response');
      }

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let accumulatedText = '';

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const chunk = decoder.decode(value, { stream: true });
          const lines = chunk.split('\n');

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const dataStr = line.replace('data: ', '').trim();
              if (dataStr === '[DONE]') {
                break;
              }
              try {
                const parsed = JSON.parse(dataStr);
                if (parsed.text) {
                  accumulatedText += parsed.text;
                  if (isTemporaryMode) {
                    updateLastTemporaryMessage(accumulatedText, true);
                  } else if (targetConvId) {
                    updateLastMessage(targetConvId, accumulatedText, true);
                  }
                }
              } catch (e) {
                // Ignore partial JSON chunks
              }
            }
          }
        }
      }

      // Mark generation as finished
      if (isTemporaryMode) {
        updateLastTemporaryMessage(accumulatedText, false);
      } else if (targetConvId) {
        updateLastMessage(targetConvId, accumulatedText, false);
      }
    } catch (err: any) {
      if (err.name === 'AbortError') {
        console.log('Generation stopped by user');
      } else {
        const fallbackErr = "I encountered a brief disruption connecting to my reasoning engine. Please try sending your message again.";
        if (isTemporaryMode) {
          updateLastTemporaryMessage(fallbackErr, false);
        } else if (targetConvId) {
          updateLastMessage(targetConvId, fallbackErr, false);
        }
      }
    } finally {
      setIsGenerating(false);
      abortControllerRef.current = null;
    }
  };

  const handleStopGenerating = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      setIsGenerating(false);
    }
  };

  const handleRegenerate = () => {
    if (activeMessages.length < 2) return;
    const lastUserMsg = [...activeMessages].reverse().find(m => m.role === 'user');
    if (lastUserMsg) {
      handleSendMessage(lastUserMsg.content, []);
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#FAF7F2] dark:bg-[#161214] text-[#2A2325] dark:text-[#F5ECEF]">
      {/* Collapsible Left Navigation Sidebar */}
      <Sidebar />

      {/* Main Conversation Workspace */}
      <main className="flex-1 flex flex-col h-full min-w-0 relative">
        {/* Top Header */}
        <ChatHeader />

        {/* Temporary Mode Warning Banner - Only shown when active */}
        {isTemporaryMode && (
          <div className="px-4 py-2 bg-purple-50 dark:bg-purple-950/40 border-b border-purple-200 dark:border-purple-800 text-xs text-purple-800 dark:text-purple-200 flex items-center justify-center gap-2 font-medium animate-in fade-in duration-150">
            <ShieldAlert className="w-4 h-4 text-purple-600 dark:text-purple-400" />
            <span>Temporary Chat Active — Messages in this session will disappear completely once you exit temporary mode.</span>
          </div>
        )}

        {/* Main Workspace Body: Landing Screen or Conversation Canvas */}
        {isLandingScreen ? (
          <LandingScreen
            onSendMessage={handleSendMessage}
            isGenerating={isGenerating}
          />
        ) : (
          <>
            {/* Conversation Message Canvas */}
            <div className="flex-1 overflow-y-auto px-4 py-6">
              <div className="max-w-3xl mx-auto">
                {activeMessages.map((msg) => (
                  <MessageBubble
                    key={msg.id}
                    message={msg}
                    onRegenerate={msg.role === 'assistant' ? handleRegenerate : undefined}
                  />
                ))}
                <div ref={messagesEndRef} />
              </div>
            </div>

            {/* Fixed Message Composer */}
            <Composer
              onSendMessage={handleSendMessage}
              isGenerating={isGenerating}
              onStopGenerating={handleStopGenerating}
            />
          </>
        )}
      </main>

      {/* Modals & Dialogs */}
      <AuthModal
        isOpen={activeModal === 'auth'}
        onSuccess={(user) => {
          setCurrentUser(user);
          setActiveModal(null);
        }}
        onClose={() => {
          setActiveModal(null);
        }}
      />
      <SettingsModal
        isOpen={activeModal === 'settings'}
        onClose={() => setActiveModal(null)}
      />
      <ShareModal
        isOpen={activeModal === 'share'}
        onClose={() => setActiveModal(null)}
      />
      <ProfileModal
        isOpen={activeModal === 'profile'}
        onClose={() => setActiveModal(null)}
      />
      <UpgradeModal
        isOpen={activeModal === 'upgrade'}
        onClose={() => setActiveModal(null)}
      />
    </div>
  );
}
