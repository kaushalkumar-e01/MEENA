'use client';

import React, { useState, useRef, useEffect } from 'react';
import {
  MessageCircle,
  Sun,
  Compass,
  Languages,
  Plus,
  ArrowUp,
  Mic,
  MicOff,
  Image,
  FileText,
  X,
  Paperclip,
  ArrowUpRight
} from 'lucide-react';

interface LandingScreenProps {
  onSendMessage: (text: string, attachments: File[]) => void;
  isGenerating?: boolean;
}

interface SuggestionCard {
  id: string;
  title: string;
  description: string;
  prompt: string;
  icon: React.ComponentType<{ className?: string }>;
}

const SUGGESTIONS: SuggestionCard[] = [
  {
    id: 'general',
    title: 'General Conversation',
    description: 'Talk about daily life, ideas, or casual topics.',
    prompt: "Hello MEENA! I'd like to have a general conversation about daily life and ideas.",
    icon: MessageCircle,
  },
  {
    id: 'reflect',
    title: 'Reflect on My Day',
    description: 'Take a mindful pause to process thoughts and emotions.',
    prompt: "I'd like to take a moment to pause and reflect on my day and process my thoughts.",
    icon: Sun,
  },
  {
    id: 'learn',
    title: 'Learn Something New',
    description: 'Explore concepts in science, philosophy, or programming.',
    prompt: 'Can you explain an interesting concept in science or programming in simple terms?',
    icon: Compass,
  },
  {
    id: 'language',
    title: 'Practice a Foreign Language',
    description: 'Practice conversational French, Spanish, or Hindi.',
    prompt: 'Can we practice a foreign language together? I would like to improve my conversational skills.',
    icon: Languages,
  },
];

export function LandingScreen({ onSendMessage, isGenerating = false }: LandingScreenProps) {
  const [text, setText] = useState('');
  const [attachments, setAttachments] = useState<File[]>([]);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
    }
  }, [text]);

  // Voice recording timer
  useEffect(() => {
    let timer: NodeJS.Timeout | undefined;
    if (isRecording) {
      timer = setInterval(() => setRecordingSeconds((s) => s + 1), 1000);
    } else {
      setRecordingSeconds(0);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [isRecording]);

  const handleSend = (textToSend?: string) => {
    const messageText = (textToSend ?? text).trim();
    if ((!messageText && attachments.length === 0) || isGenerating) return;

    onSendMessage(messageText, attachments);
    setText('');
    setAttachments([]);
    if (textareaRef.current) {
      textareaRef.current.style.height = '52px';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleCardClick = (prompt: string) => {
    // Populate the input box and focus so the user can review or hit send
    setText(prompt);
    if (textareaRef.current) {
      textareaRef.current.focus();
    }
  };

  const handleCardQuickSend = (e: React.MouseEvent, prompt: string) => {
    e.stopPropagation();
    handleSend(prompt);
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setAttachments((prev) => [...prev, ...Array.from(e.target.files!)]);
      setIsMenuOpen(false);
    }
  };

  const removeAttachment = (index: number) => {
    setAttachments((prev) => prev.filter((_, i) => i !== index));
  };

  // Web Speech API Voice Dictation
  const toggleRecording = () => {
    if (typeof window === 'undefined') return;
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
      alert("Speech recognition isn't supported in this browser. Please try Chrome or Edge.");
      return;
    }

    if (isRecording) {
      setIsRecording(false);
    } else {
      const SpeechRecognition =
        (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      const recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = true;

      recognition.onstart = () => setIsRecording(true);
      recognition.onresult = (event: any) => {
        const transcript = Array.from(event.results)
          .map((r: any) => r[0].transcript)
          .join('');
        setText((prev) => (prev ? prev + ' ' : '') + transcript);
      };
      recognition.onerror = () => setIsRecording(false);
      recognition.onend = () => setIsRecording(false);
      recognition.start();
    }
  };

  return (
    <div className="flex-1 flex flex-col items-center justify-center px-4 py-8 max-w-3xl mx-auto w-full animate-in fade-in duration-300">
      {/* Hidden inputs for attachments */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={handleFileSelect}
        className="hidden"
        multiple
      />
      <input
        type="file"
        ref={imageInputRef}
        onChange={handleFileSelect}
        accept="image/*"
        className="hidden"
        multiple
      />

      {/* 1. Main Welcome Section */}
      <div className="flex flex-col items-center text-center space-y-3 mb-8 select-none">
        {/* Existing MEENA Logo without text underneath */}
        <div className="w-14 h-14 rounded-2xl bg-accent-100 dark:bg-accent-500/20 text-accent-500 flex items-center justify-center font-bold text-2xl shadow-sm transition-transform hover:scale-105 duration-200">
          M
        </div>

        <div className="space-y-1.5 pt-1">
          <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-text-primary-light dark:text-text-primary-dark">
            Hello! I&apos;m MEENA.
          </h1>
          <p className="text-sm sm:text-base text-text-secondary-light dark:text-text-secondary-dark max-w-md mx-auto leading-relaxed">
            Your space for thoughtful conversations, learning, and exploration.
          </p>
        </div>
      </div>

      {/* 2. Prominent Chat Input Box */}
      <div className="w-full max-w-2xl mb-8">
        {/* Attachment Previews Strip */}
        {attachments.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-2 p-2 bg-white/60 dark:bg-[#1F191C]/60 rounded-xl border border-[#E7DFD7] dark:border-[#382F34]">
            {attachments.map((file, i) => (
              <div
                key={i}
                className="flex items-center gap-1.5 px-2.5 py-1 bg-white dark:bg-[#292226] border border-[#E7DFD7] dark:border-[#382F34] rounded-lg text-xs"
              >
                <Paperclip className="w-3.5 h-3.5 text-accent-500" />
                <span className="max-w-[140px] truncate text-text-primary-light dark:text-text-primary-dark">
                  {file.name}
                </span>
                <button
                  onClick={() => removeAttachment(i)}
                  className="text-text-muted-light hover:text-red-500 ml-1 transition"
                  title="Remove attachment"
                >
                  <X className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="relative bg-white dark:bg-[#1F191C] border border-[#E7DFD7] dark:border-[#382F34] rounded-2xl shadow-sm focus-within:ring-2 focus-within:ring-accent-300/40 focus-within:border-accent-400 transition-all p-2.5 flex items-end gap-2">
          {/* Plus / Attachment Menu */}
          <div className="relative">
            <button
              onClick={() => setIsMenuOpen(!isMenuOpen)}
              className="p-2 rounded-xl text-text-muted-light dark:text-text-muted-dark hover:bg-black/5 dark:hover:bg-white/5 hover:text-accent-500 transition"
              title="Attach file or image"
              type="button"
            >
              <Plus className="w-4 h-4" />
            </button>

            {/* Menu Popover */}
            {isMenuOpen && (
              <div className="absolute bottom-12 left-0 w-44 bg-white dark:bg-[#1F191C] border border-[#E7DFD7] dark:border-[#382F34] rounded-2xl shadow-xl p-1.5 z-50 text-xs space-y-0.5">
                <button
                  type="button"
                  onClick={() => imageInputRef.current?.click()}
                  className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-black/5 dark:hover:bg-white/5 text-text-primary-light dark:text-text-primary-dark transition text-left"
                >
                  <Image className="w-4 h-4 text-accent-500" />
                  <span>Upload Image</span>
                </button>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-black/5 dark:hover:bg-white/5 text-text-primary-light dark:text-text-primary-dark transition text-left"
                >
                  <FileText className="w-4 h-4 text-accent-500" />
                  <span>Upload Document</span>
                </button>
              </div>
            )}
          </div>

          {/* Text Area */}
          <div className="flex-1 min-w-0">
            <textarea
              ref={textareaRef}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                isRecording ? `Listening... (${recordingSeconds}s)` : 'Ask MEENA anything...'
              }
              rows={1}
              className="w-full bg-transparent border-none outline-none resize-none py-1.5 text-[15px] leading-relaxed text-text-primary-light dark:text-text-primary-dark placeholder:text-text-muted-light dark:placeholder:text-text-muted-dark"
            />
          </div>

          {/* Voice Microphone */}
          <button
            type="button"
            onClick={toggleRecording}
            className={`p-2 rounded-xl transition ${
              isRecording
                ? 'bg-red-50 dark:bg-red-950/40 text-red-500 animate-pulse'
                : 'text-text-muted-light dark:text-text-muted-dark hover:bg-black/5 dark:hover:bg-white/5 hover:text-accent-500'
            }`}
            title={isRecording ? 'Stop recording' : 'Voice input'}
          >
            {isRecording ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>

          {/* Send Button */}
          <button
            type="button"
            onClick={() => handleSend()}
            disabled={(!text.trim() && attachments.length === 0) || isGenerating}
            className={`w-9 h-9 rounded-xl flex items-center justify-center transition shadow-sm ${
              text.trim() || attachments.length > 0
                ? 'bg-accent-500 hover:bg-accent-600 text-white cursor-pointer'
                : 'bg-black/5 dark:bg-white/5 text-text-muted-light dark:text-text-muted-dark cursor-not-allowed'
            }`}
            title="Send message"
          >
            <ArrowUp className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* 3. Conversation Suggestions / Starter Prompts */}
      <div className="w-full max-w-2xl">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {SUGGESTIONS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.id}
                onClick={() => handleCardClick(item.prompt)}
                className="group relative p-4 bg-white dark:bg-[#1F191C] border border-[#E7DFD7] dark:border-[#382F34] hover:border-accent-400 dark:hover:border-accent-400 rounded-2xl text-left transition-all duration-150 shadow-xs hover:shadow-md cursor-pointer flex flex-col justify-between min-h-[96px]"
              >
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <div className="flex items-center gap-2">
                      <div className="w-7 h-7 rounded-lg bg-accent-50 dark:bg-accent-500/10 text-accent-500 flex items-center justify-center">
                        <Icon className="w-3.5 h-3.5" />
                      </div>
                      <h3 className="font-medium text-xs sm:text-sm text-text-primary-light dark:text-text-primary-dark">
                        {item.title}
                      </h3>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => handleCardQuickSend(e, item.prompt)}
                      className="opacity-0 group-hover:opacity-100 p-1 rounded-lg text-accent-500 hover:bg-accent-50 dark:hover:bg-accent-500/10 transition"
                      title="Send immediately"
                    >
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <p className="text-[11px] sm:text-xs text-text-secondary-light dark:text-text-secondary-dark line-clamp-2 pl-9">
                    {item.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Footer Disclaimer */}
      <p className="text-[11px] text-center text-text-muted-light dark:text-text-muted-dark mt-8 tracking-wide select-none">
        MEENA may produce thoughtful insights. Please verify important information.
      </p>
    </div>
  );
}

