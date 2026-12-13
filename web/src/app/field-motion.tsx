"use client";

import { Pause, Play } from "lucide-react";
import { useRef, useState, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";

import styles from "./landing.module.css";

const reducedMotion = "(prefers-reduced-motion: reduce)";
const reducedData = "(prefers-reduced-data: reduce)";

type NetworkInformation = EventTarget & {
  saveData?: boolean;
  effectiveType?: string;
};

function getConnection() {
  return (navigator as Navigator & { connection?: NetworkInformation }).connection;
}

function subscribeToMotionPreferences(onChange: () => void) {
  const motion = window.matchMedia(reducedMotion);
  const data = window.matchMedia(reducedData);
  const connection = getConnection();

  window.addEventListener("load", onChange);
  motion.addEventListener("change", onChange);
  data.addEventListener("change", onChange);
  connection?.addEventListener("change", onChange);

  return () => {
    window.removeEventListener("load", onChange);
    motion.removeEventListener("change", onChange);
    data.removeEventListener("change", onChange);
    connection?.removeEventListener("change", onChange);
  };
}

function canLoadMotion() {
  const connection = getConnection();

  return (
    document.readyState === "complete" &&
    !window.matchMedia(reducedMotion).matches &&
    !window.matchMedia(reducedData).matches &&
    !connection?.saveData &&
    connection?.effectiveType !== "slow-2g" &&
    connection?.effectiveType !== "2g"
  );
}

function FieldVideo({ english }: { english: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const attemptedAutoplay = useRef(false);
  const [status, setStatus] = useState<"loading" | "playing" | "paused" | "blocked" | "failed">(
    "loading",
  );

  function play() {
    void video.current?.play().catch((error: unknown) => {
      if (error instanceof DOMException && error.name === "NotAllowedError") {
        setStatus("blocked");
      }
    });
  }

  function startWhenReady() {
    if (!attemptedAutoplay.current) {
      attemptedAutoplay.current = true;
      play();
    }
  }

  if (status === "failed") return null;

  const isPlaying = status === "playing";

  return (
    <>
      <video
        ref={video}
        className={styles.fieldClip}
        data-playing={isPlaying}
        data-visible={isPlaying || status === "paused"}
        src="/landing/mustard-breeze.mp4"
        aria-hidden="true"
        preload="auto"
        muted
        loop
        playsInline
        onCanPlay={startWhenReady}
        onPlaying={() => setStatus("playing")}
        onPause={() => setStatus((previous) => (previous === "playing" ? "paused" : previous))}
        onError={() => setStatus("failed")}
      />
      {status !== "loading" && (
        <Button
          type="button"
          variant="ghost"
          className={styles.motionControl}
          onClick={() => (isPlaying ? video.current?.pause() : play())}
        >
          {isPlaying ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
          {isPlaying
            ? (english ? "Pause motion" : "ফুলের দোলা থামান")
            : (english ? "Play motion" : "ফুলের দোলা চালু করুন")}
        </Button>
      )}
    </>
  );
}

export function FieldMotion({ english }: { english: boolean }) {
  const motionAllowed = useSyncExternalStore(subscribeToMotionPreferences, canLoadMotion, () => false);

  return motionAllowed ? <FieldVideo english={english} /> : null;
}

