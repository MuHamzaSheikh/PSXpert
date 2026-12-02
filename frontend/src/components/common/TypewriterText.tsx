import React, { useState, useEffect, useRef } from 'react';

interface TypewriterTextProps {
  text: string;
  speed?: number; // ms per chunk
  onComplete?: () => void;
  className?: string;
}

export const TypewriterText: React.FC<TypewriterTextProps> = ({
  text,
  speed = 12,
  onComplete,
  className = '',
}) => {
  const [displayedLength, setDisplayedLength] = useState(0);
  const isComplete = displayedLength >= text.length;
  const timeoutRef = useRef<any>(null);

  useEffect(() => {
    // If text changes completely, reset
    setDisplayedLength(0);
  }, [text]);

  useEffect(() => {
    if (displayedLength < text.length) {
      timeoutRef.current = setTimeout(() => {
        // Increment by small word chunks (1-3 chars) for organic speed
        const increment = Math.min(3, text.length - displayedLength);
        setDisplayedLength(prev => prev + increment);
      }, speed);

      return () => {
        if (timeoutRef.current) clearTimeout(timeoutRef.current);
      };
    } else {
      if (onComplete) onComplete();
    }
  }, [displayedLength, text, speed, onComplete]);

  // Handle markdown simple bold and bullet styling cleanly
  const currentText = text.slice(0, displayedLength);

  return (
    <div className={`whitespace-pre-wrap leading-relaxed ${className}`}>
      {currentText}
      {!isComplete && (
        <span className="inline-block w-1.5 h-4 ml-0.5 bg-deep-jade animate-pulse align-middle" />
      )}
    </div>
  );
};
