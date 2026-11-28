import "./WelcomePage.css";

type Props = {
  onEnter: () => void;
};

function Sparkle({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M12 2L14.2 9.8L22 12L14.2 14.2L12 22L9.8 14.2L2 12L9.8 9.8L12 2Z"
        fill="currentColor" />
    </svg>
  );
}

export default function WelcomePage({ onEnter }: Props) {
  return (
    <main className="welcome-page">
      <div className="welcome-orb welcome-orb-one" />
      <div className="welcome-orb welcome-orb-two" />
      <div className="welcome-orb welcome-orb-three" />

      <div className="welcome-content">
        <header className="welcome-brand">
          <span className="welcome-brand-mark"><Sparkle size={23} /></span>
          <span>Expera</span>
        </header>

        <section className="welcome-main">
          <div className="welcome-copy">
            <span className="welcome-label">EXPERIMENT INTELLIGENCE STUDIO</span>

            <h1>
              Build better
              <br />
              <em>Experiments.</em>
            </h1>

            <p>
              From idea to insight — a little more clarity,
              a little more confidence.
            </p>

            <button className="welcome-button" onClick={onEnter}>
              Get Started
              
            </button>
          </div>

          <div className="welcome-art" aria-hidden="true">
            <div className="welcome-orbit orbit-one" />
            <div className="welcome-orbit orbit-two" />

            <div className="welcome-symbol">
              <span className="symbol-top"><Sparkle size={18} /></span>
              <span className="symbol-center">E</span>
              <span className="symbol-bottom">·</span>
            </div>

            <div className="welcome-float float-one"><Sparkle size={17} /></div>
            <div className="welcome-float float-two">↗</div>
            <div className="welcome-float float-three"><Sparkle size={14} /></div>
          </div>
        </section>

        <footer className="welcome-footer">
          <span>PLAN · TEST · IMPROVE</span>
          <span>MADE FOR EXPERIMENTS THAT MATTER</span>
        </footer>
      </div>
    </main>
  );
}



