import type { CSSProperties } from "react";

// Keep the final text available to assistive technology while the digits roll visually.
export default function AnimatedCount({ text }: { text: string }) {
  return text.split(/([0-9]+)/).map((part, index) => {
    if (index % 2 === 0) return part;
    return (
      <span key={index} className="count-value">
        <span className="sr-only">{part}</span>
        <span aria-hidden="true" className="count-visual">
          {Array.from(part, (digit, position) => (
            <span className="count-digit" key={position}>
              <span className="count-final" data-digit={digit} />
              <span className="count-window">
                <span className="count-strip" style={{ "--digit-offset": `-${digit}em` } as CSSProperties}>
                  {Array.from({ length: Number(digit) + 1 }, (_, step) => (
                    <span key={step} data-digit={Number(digit) - step} />
                  ))}
                </span>
              </span>
            </span>
          ))}
        </span>
      </span>
    );
  });
}
