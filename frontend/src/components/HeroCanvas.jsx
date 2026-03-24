import { useRef, useEffect } from 'react';
import './HeroCanvas.css';

const FRAME_COUNT = 26;
const FRAME_PATH = (i) => `/frames/ezgif-frame-${String(i).padStart(3, '0')}.jpg`;
const FRAME_DURATION = 90; // ms per frame (~11 fps for smooth cinematic feel)

export default function HeroCanvas() {
  const canvasRef = useRef(null);
  const animFrameRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');

    const setCanvasSize = () => {
      canvas.width = window.innerWidth * window.devicePixelRatio;
      canvas.height = window.innerHeight * window.devicePixelRatio;
      canvas.style.width = '100%';
      canvas.style.height = '100%';
    };
    setCanvasSize();

    // Preload all frames
    const images = [];
    let loadedCount = 0;
    let currentFrame = 0;
    let lastTime = 0;

    const drawFrame = (index) => {
      const img = images[index];
      if (!img || !img.complete) return;

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Cover-fit the image
      const cW = canvas.width;
      const cH = canvas.height;
      const iW = img.naturalWidth;
      const iH = img.naturalHeight;
      const scale = Math.max(cW / iW, cH / iH);
      const drawW = iW * scale;
      const drawH = iH * scale;
      const drawX = (cW - drawW) / 2;
      const drawY = (cH - drawH) / 2;

      ctx.drawImage(img, drawX, drawY, drawW, drawH);
    };

    // Animation — play once through all frames, stop on last
    const animate = (timestamp) => {
      if (timestamp - lastTime >= FRAME_DURATION) {
        lastTime = timestamp;
        drawFrame(currentFrame);

        if (currentFrame < FRAME_COUNT - 1) {
          currentFrame++;
        } else {
          // Reached last frame — stop
          return;
        }
      }
      animFrameRef.current = requestAnimationFrame(animate);
    };

    for (let i = 1; i <= FRAME_COUNT; i++) {
      const img = new Image();
      img.src = FRAME_PATH(i);
      img.onload = () => {
        loadedCount++;
        if (loadedCount === 1) drawFrame(0);
        if (loadedCount === FRAME_COUNT) {
          // All loaded — start the animation loop
          animFrameRef.current = requestAnimationFrame(animate);
        }
      };
      images.push(img);
    }

    const handleResize = () => {
      setCanvasSize();
      drawFrame(currentFrame);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, []);

  return (
    <div className="hero-canvas-wrapper">
      <canvas ref={canvasRef} className="hero-canvas" />
      <div className="canvas-vignette" />
      <div className="canvas-scanlines" />
    </div>
  );
}
