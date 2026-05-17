import * as Slider from '@radix-ui/react-slider';
import { useMemo } from 'react';
import './SentimentRangeSlider.css';

interface SentimentRangeSliderProps {
  min: number;
  max: number;
  onChange: (min: number, max: number) => void;
  colors: {
    positive: string;
    neutral: string;
    negative: string;
    labels: {
      positive: string;
      neutral: string;
      negative: string;
    };
  };
}

function sentimentColor(value: number, colors: SentimentRangeSliderProps['colors']): string {
  if (value >= 0.33) return colors.positive;
  if (value <= -0.33) return colors.negative;
  return colors.neutral;
}

export function SentimentRangeSlider({ min, max, onChange, colors }: SentimentRangeSliderProps) {
  const gradientStops = useMemo(() => {
    return `linear-gradient(to right, ${colors.negative} 0%, ${colors.neutral} 50%, ${colors.positive} 100%)`;
  }, [colors]);

  const handleValueChange = (values: number[]) => {
    onChange(values[0], values[1]);
  };

  return (
    <div className="sentiment-range-slider">
      <div className="slider-labels-top">
        <span className="emoji-label">{colors.labels.negative}</span>
        <span className="emoji-label">{colors.labels.neutral}</span>
        <span className="emoji-label">{colors.labels.positive}</span>
      </div>

      <div className="slider-wrapper">
        <Slider.Root
          className="slider-root"
          value={[min, max]}
          onValueChange={handleValueChange}
          min={-1}
          max={1}
          step={0.1}
          minStepsBetweenThumbs={1}
        >
          <div className="slider-track-container">
            <div
              className="slider-track-background"
              style={{ background: gradientStops, opacity: 0.3 }}
            />
            <Slider.Track className="slider-track">
              <Slider.Range className="slider-range" />
            </Slider.Track>
          </div>

          <Slider.Thumb
            className="slider-thumb"
            aria-label="Минимальное значение"
          />
          <Slider.Thumb
            className="slider-thumb"
            aria-label="Максимальное значение"
          />
        </Slider.Root>

        <span
          className="slider-value-label"
          style={{
            position: 'absolute',
            left: `${((min + 1) / 2) * 100}%`,
            transform: 'translateX(-50%)',
            bottom: '-1.25rem',
            color: sentimentColor(min, colors),
          }}
        >
          {min >= 0 ? '+' : ''}{min.toFixed(1)}
        </span>
        <span
          className="slider-value-label"
          style={{
            position: 'absolute',
            left: `${((max + 1) / 2) * 100}%`,
            transform: 'translateX(-50%)',
            bottom: '-1.25rem',
            color: sentimentColor(max, colors),
          }}
        >
          {max >= 0 ? '+' : ''}{max.toFixed(1)}
        </span>
      </div>
    </div>
  );
}
