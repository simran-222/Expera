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
            <svg className="welcome-sculpture" viewBox="0 0 460 440" fill="none" aria-hidden="true">
  <defs>
    <linearGradient id="exp-card" x1="120" y1="85" x2="340" y2="330" gradientUnits="userSpaceOnUse">
      <stop stopColor="#FFFDF7"/>
      <stop offset="1" stopColor="#ECEDE3"/>
    </linearGradient>
    <linearGradient id="exp-a" x1="145" y1="165" x2="210" y2="250" gradientUnits="userSpaceOnUse">
      <stop stopColor="#F5B7A4"/>
      <stop offset="1" stopColor="#E88F7B"/>
    </linearGradient>
    <linearGradient id="exp-b" x1="255" y1="165" x2="320" y2="250" gradientUnits="userSpaceOnUse">
      <stop stopColor="#B8C8A9"/>
      <stop offset="1" stopColor="#879B78"/>
    </linearGradient>
    <filter id="exp-shadow" x="55" y="65" width="360" height="330" filterUnits="userSpaceOnUse">
      <feGaussianBlur stdDeviation="16"/>
    </filter>
  </defs>

  <circle cx="228" cy="215" r="173" fill="#849579" opacity=".10"/>
  <circle cx="350" cy="104" r="38" fill="#F19B86" opacity=".13"/>
  <circle cx="100" cy="317" r="25" fill="#D5D8C7" opacity=".3"/>
  <ellipse cx="229" cy="342" rx="138" ry="18" fill="#20291F" opacity=".16" filter="url(#exp-shadow)"/>

  <g transform="rotate(-4 230 225)">
    <rect x="104" y="98" width="254" height="235" rx="25" fill="#20291F" opacity=".12"/>
    <rect x="96" y="88" width="254" height="235" rx="25" fill="url(#exp-card)" stroke="#FFFDF7" strokeWidth="2"/>

    <circle cx="119" cy="111" r="4" fill="#F19B86"/>
    <circle cx="132" cy="111" r="4" fill="#B5C2A4"/>
    <circle cx="145" cy="111" r="4" fill="#D5D8C7"/>
    <path d="M112 131H334" stroke="#DDE0D3" strokeWidth="1.5"/>

    <text x="120" y="154" fill="#414C3D" fontSize="12" fontFamily="sans-serif" fontWeight="700" letterSpacing="1">EXPERIMENT</text>
    <text x="120" y="169" fill="#909989" fontSize="9" fontFamily="sans-serif">Checkout redesign</text>

    <rect x="119" y="184" width="94" height="111" rx="14" fill="#F3E8E1"/>
    <rect x="229" y="184" width="94" height="111" rx="14" fill="#E4EADD"/>

    <rect x="130" y="194" width="25" height="18" rx="6" fill="#E9A18E"/>
    <text x="142.5" y="206.5" fill="#414C3D" fontSize="10" fontFamily="sans-serif" fontWeight="700" textAnchor="middle">A</text>
    <rect x="240" y="194" width="25" height="18" rx="6" fill="#9FB18F"/>
    <text x="252.5" y="206.5" fill="#414C3D" fontSize="10" fontFamily="sans-serif" fontWeight="700" textAnchor="middle">B</text>

    <rect x="130" y="221" width="72" height="7" rx="3.5" fill="#D8BFB3"/>
    <rect x="130" y="234" width="54" height="5" rx="2.5" fill="#E0CDC3"/>
    <rect x="130" y="245" width="65" height="5" rx="2.5" fill="#E0CDC3"/>
    <rect x="130" y="263" width="72" height="21" rx="10.5" fill="#D98F7C"/>
    <text x="166" y="276.5" fill="#FFFDF7" fontSize="8" fontFamily="sans-serif" fontWeight="700" textAnchor="middle">CONTINUE</text>

    <rect x="240" y="221" width="72" height="7" rx="3.5" fill="#B4C1A7"/>
    <rect x="240" y="234" width="54" height="5" rx="2.5" fill="#CCD5C3"/>
    <rect x="240" y="245" width="65" height="5" rx="2.5" fill="#CCD5C3"/>
    <rect x="240" y="263" width="72" height="21" rx="10.5" fill="#849579"/>
    <text x="276" y="276.5" fill="#FFFDF7" fontSize="8" fontFamily="sans-serif" fontWeight="700" textAnchor="middle">CONTINUE</text>

    <path d="M166 301V307H276V301" stroke="#AAB69D" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <circle cx="221" cy="307" r="4" fill="#D98F7C"/>
  </g>

  <g transform="rotate(7 335 294)">
    <rect x="278" y="271" width="104" height="67" rx="15" fill="#20291F" opacity=".12"/>
    <rect x="270" y="263" width="104" height="67" rx="15" fill="#FFFDF7" stroke="#E4E6DA" strokeWidth="1.5"/>
    <circle cx="291" cy="285" r="10" fill="#E5EDDF"/>
    <path d="M286 285L290 289L297 281" stroke="#718267" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
    <text x="306" y="288" fill="#718267" fontSize="8" fontFamily="sans-serif" fontWeight="700" letterSpacing=".5">VERIFIED</text>
    <text x="289" y="309" fill="#414C3D" fontSize="12" fontFamily="sans-serif" fontWeight="700">Variant B</text>
    <rect x="289" y="316" width="60" height="3" rx="1.5" fill="#D5D8C7"/>
  </g>

  <g transform="rotate(-8 92 175)">
    <rect x="66" y="154" width="55" height="43" rx="12" fill="#F19B86"/>
    <path d="M82 176L89 183L105 166" stroke="#414C3D" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
  </g>

  <path d="M366 176L373 189L386 196L373 203L366 216L359 203L346 196L359 189L366 176Z" fill="#F19B86"/>
  <path d="M82 251L87 261L97 266L87 271L82 281L77 271L67 266L77 261L82 251Z" fill="#B5C2A4"/>
  <circle cx="374" cy="241" r="5" fill="#D5D8C7"/>
  <circle cx="112" cy="125" r="4" fill="#F19B86"/>
</svg>
          </div>
        </section>

        <footer className="welcome-footer">
        </footer>
      </div>
    </main>
  );
}





