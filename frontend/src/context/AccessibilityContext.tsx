import React, { createContext, useContext, useEffect, useState } from 'react';

export interface AccessibilitySettings {
  theme: 'light' | 'dark';
  largeText: boolean;
  highContrast: boolean;
  reduceMotion: boolean;
}

const DEFAULT_SETTINGS: AccessibilitySettings = {
  theme: 'light',
  largeText: false,
  highContrast: false,
  reduceMotion: false,
};

interface AccessibilityContextValue {
  settings: AccessibilitySettings;
  toggleTheme: () => void;
  setTheme: (theme: 'light' | 'dark') => void;
  toggleLargeText: () => void;
  toggleHighContrast: () => void;
  toggleReduceMotion: () => void;
  resetSettings: () => void;
}

const AccessibilityContext = createContext<AccessibilityContextValue | undefined>(undefined);
const STORAGE_KEY = 'placeiq_a11y_settings';

export const AccessibilityProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [settings, setSettings] = useState<AccessibilitySettings>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        return { ...DEFAULT_SETTINGS, ...JSON.parse(saved) };
      }
    } catch {
      // ignore storage errors
    }
    return DEFAULT_SETTINGS;
  });

  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute('data-theme', settings.theme);
    root.setAttribute('data-large-text', String(settings.largeText));
    root.setAttribute('data-contrast', settings.highContrast ? 'high' : 'normal');
    root.setAttribute('data-reduce-motion', String(settings.reduceMotion));
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // ignore storage errors
    }
  }, [settings]);

  const toggleTheme = () =>
    setSettings((s) => ({ ...s, theme: s.theme === 'light' ? 'dark' : 'light' }));

  const setTheme = (theme: 'light' | 'dark') =>
    setSettings((s) => ({ ...s, theme }));

  const toggleLargeText = () =>
    setSettings((s) => ({ ...s, largeText: !s.largeText }));

  const toggleHighContrast = () =>
    setSettings((s) => ({ ...s, highContrast: !s.highContrast }));

  const toggleReduceMotion = () =>
    setSettings((s) => ({ ...s, reduceMotion: !s.reduceMotion }));

  const resetSettings = () => setSettings(DEFAULT_SETTINGS);

  return (
    <AccessibilityContext.Provider
      value={{
        settings,
        toggleTheme,
        setTheme,
        toggleLargeText,
        toggleHighContrast,
        toggleReduceMotion,
        resetSettings,
      }}
    >
      {children}
    </AccessibilityContext.Provider>
  );
};

export function useAccessibility() {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) {
    throw new Error('useAccessibility must be used inside AccessibilityProvider');
  }
  return ctx;
}
