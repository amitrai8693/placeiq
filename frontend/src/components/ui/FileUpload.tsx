import React, { useRef, useState } from 'react';
import { FileText, UploadCloud } from 'lucide-react';
import { Button } from './Button';

interface FileUploadProps {
  accept?: string;
  maxSizeMb?: number;
  onFileSelect: (file: File) => void;
  label?: string;
  helperText?: string;
  disabled?: boolean;
}

export const FileUpload: React.FC<FileUploadProps> = ({
  accept = '.pdf,.docx',
  maxSizeMb = 5,
  onFileSelect,
  label = 'Upload Resume (PDF or DOCX)',
  helperText = 'Max size 5MB. Single-column ATS formats parse best.',
  disabled = false,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const validateAndEmit = (file: File) => {
    setError(null);
    if (file.size > maxSizeMb * 1024 * 1024) {
      setError(`File exceeds ${maxSizeMb}MB limit.`);
      return;
    }
    setSelectedName(file.name);
    onFileSelect(file);
  };

  return (
    <div className="w-full">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          if (disabled) return;
          const file = e.dataTransfer.files?.[0];
          if (file) validateAndEmit(file);
        }}
        className={`rounded-panel nb-border p-6 text-center transition-colors ${
          dragActive ? 'bg-highlight text-[#111111]' : 'bg-surface-warm text-ink'
        } nb-shadow-sm`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          disabled={disabled}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) validateAndEmit(file);
          }}
        />
        <div className="flex flex-col items-center gap-3">
          <div className="w-12 h-12 rounded-[14px] bg-surface nb-border nb-shadow-sm flex items-center justify-center">
            {selectedName ? <FileText className="w-6 h-6 text-accent" /> : <UploadCloud className="w-6 h-6 text-ink" />}
          </div>
          <div>
            <p className="font-display font-bold text-base">{label}</p>
            <p className="text-xs text-muted mt-1">{helperText}</p>
          </div>
          {selectedName && (
            <p className="text-xs font-display font-bold px-3 py-1 rounded-pill bg-surface nb-border">
              Selected: {selectedName}
            </p>
          )}
          <Button
            variant="secondary"
            size="sm"
            disabled={disabled}
            onClick={() => inputRef.current?.click()}
          >
            Choose File
          </Button>
          {error && <p className="text-xs font-bold text-danger">{error}</p>}
        </div>
      </div>
    </div>
  );
};
