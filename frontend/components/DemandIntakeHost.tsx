"use client";

import { useEffect, useRef } from "react";

const COMPONENT_SRC = "/ai-demand-intake/demand-intake.js";
const SCRIPT_ID = "ai-demand-intake-component";

type DemandIntakeHostProps = {
  apiBase?: string;
};

/**
 * Loads the framework-free <ai-demand-intake> element and mounts it.
 * The component is copied into public/ by scripts/sync-component.mjs.
 */
export default function DemandIntakeHost({
  apiBase = "http://localhost:8000",
}: DemandIntakeHostProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!document.getElementById(SCRIPT_ID)) {
      const script = document.createElement("script");
      script.id = SCRIPT_ID;
      script.type = "module";
      script.src = COMPONENT_SRC;
      document.head.appendChild(script);
    }
  }, []);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const element = document.createElement("ai-demand-intake");
    element.setAttribute("api-base", apiBase);
    container.replaceChildren(element);

    return () => {
      element.remove();
    };
  }, [apiBase]);

  return <div ref={containerRef} className="w-full" />;
}
