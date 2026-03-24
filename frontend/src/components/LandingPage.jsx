import { useRef, useEffect } from 'react';
import { gsap } from 'gsap';
import { ArrowDown } from 'lucide-react';
import HeroCanvas from './HeroCanvas';
import './LandingPage.css';

export default function LandingPage() {
  const overlayRef = useRef(null);

  useEffect(() => {
    const overlay = overlayRef.current;
    const overline = overlay.querySelector('.landing-overline');
    const title = overlay.querySelector('.landing-title');
    const subtitle = overlay.querySelector('.landing-subtitle');
    const cta = overlay.querySelector('.landing-cta');

    // Entrance animation
    const tl = gsap.timeline({ delay: 0.3 });
    tl.to(overline, { opacity: 1, y: 0, duration: 0.8, ease: 'power3.out' })
      .to(title, { opacity: 1, y: 0, duration: 1, ease: 'power3.out' }, '-=0.5')
      .to(subtitle, { opacity: 1, y: 0, duration: 0.8, ease: 'power3.out' }, '-=0.6')
      .to(cta, { opacity: 1, y: 0, duration: 0.7, ease: 'power3.out' }, '-=0.4');

    return () => tl.kill();
  }, []);

  const scrollToAnalysis = () => {
    const section = document.getElementById('analysis-section');
    if (section) {
      section.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <section className="landing-section">
      {/* Looping canvas background */}
      <HeroCanvas />

      {/* Decorative corner brackets */}
      <div className="landing-corners">
        <div className="corner corner-tl" />
        <div className="corner corner-tr" />
        <div className="corner corner-bl" />
        <div className="corner corner-br" />
      </div>

      {/* Text Overlay */}
      <div className="landing-overlay" ref={overlayRef}>
        <p className="landing-overline">Forensic Authenticity Verification</p>
        <h1 className="landing-title">
          Deep<em>Shield</em>
        </h1>
        <p className="landing-subtitle">
          See beyond the surface — AI-powered forensic intelligence
          for detecting synthetic media.
        </p>
        <button className="landing-cta" onClick={scrollToAnalysis}>
          Begin Analysis
          <ArrowDown size={14} />
        </button>
      </div>

      {/* Scroll indicator */}
      <div className="scroll-indicator">
        <span className="scroll-indicator-text">Scroll</span>
        <div className="scroll-indicator-line" />
      </div>
    </section>
  );
}
