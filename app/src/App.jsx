import { useState } from "react";
import { Routes, Route } from "react-router-dom";
import Layout from "./Layout";
import Dashboard from "./pages/Dashboard";
import Chat from "./pages/Chat";
import Projects from "./pages/Projects";
import Artifacts from "./pages/Artifacts";
import Memory from "./pages/Memory";
import SettingsPage from "./pages/Settings";
import Skills from "./pages/Skills";
import FirstRunWizard from "./components/FirstRunWizard";

export default function App() {
  const [setupComplete, setSetupComplete] = useState(false);
  return (
    <>
      <FirstRunWizard onDone={() => setSetupComplete(true)} />
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/artifacts" element={<Artifacts />} />
          <Route path="/memory" element={<Memory />} />
          <Route path="/skills" element={<Skills />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </Layout>
    </>
  );
}
