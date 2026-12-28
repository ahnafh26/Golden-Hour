import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import App from "./App";
import "./app.css"; // after the components, so it can restyle them

createRoot(document.getElementById("root")).render(<App />);
