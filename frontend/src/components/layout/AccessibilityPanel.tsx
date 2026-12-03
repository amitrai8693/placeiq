import React from 'react';
import { Contrast, Eye, Moon, RotateCcw, Sun, Type, ZapOff } from 'lucide-react';
import { Drawer } from '../ui/Drawer';
import { Button } from '../ui/Button';
import { useAccessibility } from '../../context/AccessibilityContext';

interface AccessibilityPanelProps {
  open: boolean;
  onClose: () => void;
}

export const AccessibilityPanel: React.FC<AccessibilityPanelProps> = ({ open, onClose }) => {
  const {
    settings,
    toggleTheme,
    toggleLargeText,
    toggleHighContrast,
    toggleReduceMotion,
    resetSettings,
  } = useAccessibility();

  const ToggleRow: React.FC<{
    icon: React.ReactNode;
    title: string;
    description: string;
    active: boolean;
    onToggle: () => void;
  }> = ({ icon, title, description, active, onToggle }) => (
    <div className="flex items-center justify-between gap-4 p-4 rounded-card bg-surface-warm nb-border nb-shadow-sm">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-[12px] bg-surface nb-border flex items-center justify-center shrink-0">
          {icon}
        </div>
        <div>
          <div className="font-display font-bold text-sm">{title}</div>
          <div className="text-xs text-muted mt-0.5">{description}</div>
        </div>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={active}
        onClick={onToggle}
        className={`min-h-[44px] min-w-[68px] px-3 rounded-pill font-display font-extrabold text-xs nb-interactive ${
          active ? 'bg-highlight text-[#111111]' : 'bg-surface text-ink'
        }`}
      >
        {active ? 'ON' : 'OFF'}
      </button>
    </div>
  );

  return (
    <Drawer open={open} onClose={onClose} title="Accessibility & Display">
      <div className="flex flex-col gap-4">
        <p className="text-sm text-muted">
          Preferences are saved automatically in your browser and follow WCAG 2.1 AA contrast and focus standards.
        </p>

        <ToggleRow
          icon={settings.theme === 'dark' ? <Moon className="w-5 h-5" /> : <Sun className="w-5 h-5" />}
          title="Dark Mode"
          description="Warm dark charcoal palette (#14120F) with high-legibility cream borders."
          active={settings.theme === 'dark'}
          onToggle={toggleTheme}
        />

        <ToggleRow
          icon={<Type className="w-5 h-5" />}
          title="Larger Text"
          description="Increases base typography scale for comfortable reading."
          active={settings.largeText}
          onToggle={toggleLargeText}
        />

        <ToggleRow
          icon={<Contrast className="w-5 h-5" />}
          title="High Contrast"
          description="Maximizes ink-to-surface contrast and strengthens grid/border clarity."
          active={settings.highContrast}
          onToggle={toggleHighContrast}
        />

        <ToggleRow
          icon={<ZapOff className="w-5 h-5" />}
          title="Reduce Motion"
          description="Disables animations and transitions across all pages and charts."
          active={settings.reduceMotion}
          onToggle={toggleReduceMotion}
        />

        <div className="p-4 rounded-card bg-surface nb-border flex items-center gap-3">
          <Eye className="w-5 h-5 text-accent shrink-0" />
          <p className="text-xs text-muted">
            Keyboard tip: Use <kbd className="px-1.5 py-0.5 rounded bg-surface-warm nb-border">Tab</kbd> to navigate; every control shows a 3px accent focus ring.
          </p>
        </div>

        <Button
          variant="secondary"
          onClick={resetSettings}
          icon={<RotateCcw className="w-4 h-4" />}
          className="mt-2"
        >
          Reset to Defaults
        </Button>
      </div>
    </Drawer>
  );
};
