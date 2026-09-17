import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Analytics from "./pages/Analytics";
import Assistant from "./pages/Assistant";
import Dashboard from "./pages/Dashboard";
import Incidents from "./pages/Incidents";
import Landing from "./pages/Landing";
import ModelPerformance from "./pages/ModelPerformance";
import Predictions from "./pages/Predictions";
import Recommendations from "./pages/Recommendations";
import Resources from "./pages/Resources";
import Simulation from "./pages/Simulation";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/predictions" element={<Predictions />} />
        <Route path="/incidents" element={<Incidents />} />
        <Route path="/resources" element={<Resources />} />
        <Route path="/recommendations" element={<Recommendations />} />
        <Route path="/simulation" element={<Simulation />} />
        <Route path="/model-performance" element={<ModelPerformance />} />
        <Route path="/assistant" element={<Assistant />} />
      </Route>
    </Routes>
  );
}
