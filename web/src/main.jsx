import { createRoot } from "react-dom/client";
import "@fontsource-variable/inter";
import { Analytics } from "@vercel/analytics/react";
import App from "./App";
import { countable } from "./lib/visits";
import "./app.css"; // after the components, so it can restyle them

createRoot(document.getElementById("root")).render(<><App /><Analytics beforeSend={countable} /></>);
