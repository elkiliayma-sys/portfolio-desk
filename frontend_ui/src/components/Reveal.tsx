import React, { useEffect, useRef, useState } from 'react';

interface RevealProps {
  delay?: number;     // transition delay in ms, used to stagger several elements
  className?: string;
  children: React.ReactNode;
}

/** Fades and slides its content in when it scrolls into view (once). */
export const Reveal: React.FC<RevealProps> = ({ delay = 0, className = '', children }) => {
  const ref = useRef<HTMLDivElement | null>(null);
  const [shown, setShown] = useState<boolean>(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting) {
          setShown(true);
          io.disconnect(); // animate only the first time
        }
      },
      { threshold: 0.12 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      className={`reveal ${shown ? 'reveal-in' : ''} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
};

export default Reveal;
