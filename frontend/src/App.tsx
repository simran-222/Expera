import { useState } from "react";
import StudioShell from "./StudioShell";
import WelcomePage from "./WelcomePage";

export default function App() {
  const [entered, setEntered] = useState(false);
  const [activeNav, setActiveNav] = useState("Overview");

  if (!entered) {
    return <WelcomePage onEnter={() => setEntered(true)} />;
  }

  return (
    <StudioShell
      activeNav={activeNav}
      setActiveNav={setActiveNav}
    />
  );
}
