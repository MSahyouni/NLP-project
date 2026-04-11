"use client";

import Hls, { ErrorData, Events } from "hls.js";
import { useEffect, useRef, useState } from "react";
import { LiveChannel } from "@/components/dashboard-types";

type StreamStatus = "idle" | "live" | "buffering" | "error";

const DEFAULT_LIVE_CHANNELS: LiveChannel[] = [
  {
    id: "al-hadath",
    name: "الحدث",
    type: "hls",
    url: "https://av.alarabiya.net/alarabiapublish/alhadath.smil/playlist.m3u8"
  },
  {
    id: "al-jazeera",
    name: "الجزيرة",
    type: "hls",
    url: "https://live-hls-web-aja.getaj.net/AJA/index.m3u8"
  },
  {
    id: "syrian-news-tv",
    name: "الإخبارية السورية",
    type: "youtube-channel",
    url: "https://www.youtube.com/embed/live_stream?channel=UClm30t2F4FHzzkN9Irtr-8A&autoplay=1&mute=1&rel=0&modestbranding=1"
  }
];

const LIVE_CHANNELS_STORAGE_KEY = "basir.live.channels.v1";
const CORE_CHANNEL_IDS = new Set(DEFAULT_LIVE_CHANNELS.map((channel) => channel.id));

export function LiveChannelsPanel() {
  const [channels, setChannels] = useState<LiveChannel[]>(DEFAULT_LIVE_CHANNELS);
  const [activeChannelId, setActiveChannelId] = useState<string>(DEFAULT_LIVE_CHANNELS[0]?.id ?? "");
  const [streamStatus, setStreamStatus] = useState<StreamStatus>("idle");
  const [liveError, setLiveError] = useState<string>("");
  const [newChannelName, setNewChannelName] = useState<string>("");
  const [newChannelType, setNewChannelType] = useState<LiveChannel["type"]>("hls");
  const [newChannelUrl, setNewChannelUrl] = useState<string>("");
  const [channelFormError, setChannelFormError] = useState<string>("");
  const [draggingChannelId, setDraggingChannelId] = useState<string>("");
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    try {
      const stored = localStorage.getItem(LIVE_CHANNELS_STORAGE_KEY);
      if (!stored) {
        return;
      }

      const parsed = JSON.parse(stored) as LiveChannel[];
      const sanitized = (Array.isArray(parsed) ? parsed : []).filter(isValidChannel);
      if (sanitized.length > 0) {
        setChannels(sanitized);
      }
    } catch {
      setChannels(DEFAULT_LIVE_CHANNELS);
    }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(LIVE_CHANNELS_STORAGE_KEY, JSON.stringify(channels));
    } catch {
      // Best-effort persistence only.
    }
  }, [channels]);

  useEffect(() => {
    if (channels.length === 0) {
      setActiveChannelId("");
      return;
    }

    const stillExists = channels.some((channel) => channel.id === activeChannelId);
    if (!stillExists) {
      setActiveChannelId(channels[0].id);
    }
  }, [channels, activeChannelId]);

  const activeChannel = channels.find((channel) => channel.id === activeChannelId) ?? channels[0];

  useEffect(() => {
    setLiveError("");
    setStreamStatus("idle");

    if (!activeChannel || activeChannel.type !== "hls" || !videoRef.current) {
      if (activeChannel && activeChannel.type === "youtube-channel") {
        setStreamStatus("live");
      }
      return;
    }

    const video = videoRef.current;
    let hls: Hls | null = null;

    const handleWaiting = () => setStreamStatus("buffering");
    const handlePlaying = () => setStreamStatus("live");
    const handleError = () => setStreamStatus("error");

    video.addEventListener("waiting", handleWaiting);
    video.addEventListener("playing", handlePlaying);
    video.addEventListener("error", handleError);

    if (Hls.isSupported()) {
      hls = new Hls({ enableWorker: true });
      hls.loadSource(activeChannel.url);
      hls.attachMedia(video);
      setStreamStatus("buffering");
      hls.on(Events.ERROR, (_event: Events.ERROR, data: ErrorData) => {
        if (data.fatal) {
          setLiveError("تعذر تشغيل البث لهذه القناة حاليًا.");
          setStreamStatus("error");
        }
      });
    } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
      video.src = activeChannel.url;
      setStreamStatus("buffering");
    } else {
      setLiveError("المتصفح لا يدعم تشغيل HLS لهذا البث.");
      setStreamStatus("error");
    }

    return () => {
      if (hls) {
        hls.destroy();
      }
      video.removeEventListener("waiting", handleWaiting);
      video.removeEventListener("playing", handlePlaying);
      video.removeEventListener("error", handleError);
      video.removeAttribute("src");
      video.load();
    };
  }, [activeChannel]);

  function handleAddChannel() {
    const name = newChannelName.trim();
    const url = newChannelUrl.trim();

    if (!name || !url) {
      setChannelFormError("يرجى إدخال اسم القناة ورابط البث.");
      return;
    }

    if (!isUrlLike(url)) {
      setChannelFormError("الرابط غير صالح.");
      return;
    }

    const id = buildChannelId(name);
    const existingIds = new Set(channels.map((channel) => channel.id));
    const finalId = existingIds.has(id) ? `${id}-${Date.now()}` : id;

    const next: LiveChannel = {
      id: finalId,
      name,
      type: newChannelType,
      url
    };

    setChannels((current) => [...current, next]);
    setActiveChannelId(finalId);
    setNewChannelName("");
    setNewChannelUrl("");
    setChannelFormError("");
  }

  function handleRemoveChannel(id: string) {
    if (CORE_CHANNEL_IDS.has(id)) {
      setChannelFormError("لا يمكن حذف القنوات الأساسية.");
      return;
    }

    setChannels((current) => current.filter((channel) => channel.id !== id));
  }

  function moveChannel(id: string, direction: "up" | "down") {
    setChannels((current) => {
      const index = current.findIndex((channel) => channel.id === id);
      if (index < 0) {
        return current;
      }

      const targetIndex = direction === "up" ? index - 1 : index + 1;
      if (targetIndex < 0 || targetIndex >= current.length) {
        return current;
      }

      const updated = [...current];
      const [item] = updated.splice(index, 1);
      updated.splice(targetIndex, 0, item);
      return updated;
    });
  }

  function resetChannels() {
    setChannels(DEFAULT_LIVE_CHANNELS);
    setActiveChannelId(DEFAULT_LIVE_CHANNELS[0]?.id ?? "");
    setChannelFormError("");
  }

  function reorderChannels(sourceId: string, targetId: string) {
    if (!sourceId || !targetId || sourceId === targetId) {
      return;
    }

    setChannels((current) => {
      const sourceIndex = current.findIndex((channel) => channel.id === sourceId);
      const targetIndex = current.findIndex((channel) => channel.id === targetId);

      if (sourceIndex < 0 || targetIndex < 0) {
        return current;
      }

      const updated = [...current];
      const [moved] = updated.splice(sourceIndex, 1);
      updated.splice(targetIndex, 0, moved);
      return updated;
    });
  }

  return (
    <section className="panel-rise panel-rise-delay-2 mt-6 rounded-3xl border border-white/40 bg-white/70 p-5 shadow-panel backdrop-blur md:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-kufi text-lg font-bold text-[#002623] md:text-xl">البث المباشر للقنوات</h2>
        <div className="flex items-center gap-2">
          <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${streamStatusClassMap[streamStatus]}`}>
            {streamStatusLabelMap[streamStatus]}
          </span>
          <button
            type="button"
            className="rounded-full border border-[#988561] bg-[#f3efe4] px-3 py-1 text-xs font-semibold text-[#6b1f2a] transition hover:bg-[#efe9d8]"
            onClick={resetChannels}
          >
            استعادة القنوات الافتراضية
          </button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
        <div className="space-y-3">
          <div className="space-y-2">
            {channels.map((channel, index) => (
              <div
                key={channel.id}
                draggable
                onDragStart={() => setDraggingChannelId(channel.id)}
                onDragEnd={() => setDraggingChannelId("")}
                onDragOver={(event) => event.preventDefault()}
                onDrop={() => {
                  reorderChannels(draggingChannelId, channel.id);
                  setDraggingChannelId("");
                }}
                className={`rounded-xl border p-2 transition ${
                  channel.id === activeChannel?.id
                    ? "border-[#6b1f2a] bg-[#fff6ea]"
                    : "border-[#ddd8ca] bg-white"
                } ${draggingChannelId === channel.id ? "opacity-60" : "opacity-100"}`}
              >
                <button
                  type="button"
                  className="w-full text-right text-sm font-semibold text-[#1f1f1f]"
                  onClick={() => setActiveChannelId(channel.id)}
                >
                  {channel.name}
                </button>
                <div className="mt-2 flex items-center justify-end gap-1 text-xs">
                  <button
                    type="button"
                    className="rounded border border-[#d0c8b3] px-2 py-1 hover:bg-[#f3efe4] disabled:opacity-50"
                    onClick={() => moveChannel(channel.id, "up")}
                    disabled={index === 0}
                  >
                    لأعلى
                  </button>
                  <button
                    type="button"
                    className="rounded border border-[#d0c8b3] px-2 py-1 hover:bg-[#f3efe4] disabled:opacity-50"
                    onClick={() => moveChannel(channel.id, "down")}
                    disabled={index === channels.length - 1}
                  >
                    لأسفل
                  </button>
                  <button
                    type="button"
                    className="rounded border border-[#d9b1b8] px-2 py-1 text-[#6b1f2a] hover:bg-[#faecef] disabled:cursor-not-allowed disabled:opacity-50"
                    onClick={() => handleRemoveChannel(channel.id)}
                    disabled={CORE_CHANNEL_IDS.has(channel.id)}
                  >
                    حذف
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-[#d9d5c6] bg-[#fbfaf6] p-3">
            <p className="mb-2 text-xs font-semibold text-[#6b1f2a]">إضافة قناة جديدة</p>
            <div className="space-y-2">
              <input
                type="text"
                value={newChannelName}
                onChange={(event) => setNewChannelName(event.target.value)}
                placeholder="اسم القناة"
                className="w-full rounded border border-[#d0c8b3] bg-white px-2 py-1.5 text-sm"
              />
              <select
                value={newChannelType}
                onChange={(event) => setNewChannelType(event.target.value as LiveChannel["type"])}
                className="w-full rounded border border-[#d0c8b3] bg-white px-2 py-1.5 text-sm"
              >
                <option value="hls">HLS (.m3u8)</option>
                <option value="youtube-channel">YouTube Embed</option>
              </select>
              <input
                type="text"
                value={newChannelUrl}
                onChange={(event) => setNewChannelUrl(event.target.value)}
                placeholder="رابط البث"
                className="w-full rounded border border-[#d0c8b3] bg-white px-2 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={handleAddChannel}
                className="w-full rounded border border-[#1f5a45] bg-[#2f6f63] px-2 py-1.5 text-sm font-semibold text-white hover:bg-[#1f5a45]"
              >
                إضافة
              </button>
              {channelFormError ? (
                <p className="text-xs text-[#8c2f3a]">{channelFormError}</p>
              ) : null}
            </div>
          </div>
        </div>

        <div className="overflow-hidden rounded-2xl border border-[#d9d5c6] bg-[#0a1714]">
          {!activeChannel ? (
            <div className="flex aspect-video items-center justify-center p-4 text-sm text-[#edd8bf]">
              لا توجد قنوات حاليًا. أضف قناة للبدء.
            </div>
          ) : activeChannel.type === "youtube-channel" ? (
            <iframe
              title={activeChannel.name}
              src={activeChannel.url}
              className="aspect-video h-auto w-full"
              allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
              allowFullScreen
              loading="lazy"
              referrerPolicy="strict-origin-when-cross-origin"
            />
          ) : (
            <video
              ref={videoRef}
              className="aspect-video h-auto w-full"
              controls
              autoPlay
              muted
              playsInline
            />
          )}

          {liveError ? (
            <p className="border-t border-[#1b2d28] bg-[#10211d] px-3 py-2 text-xs text-[#edd8bf]">{liveError}</p>
          ) : null}
        </div>
      </div>
    </section>
  );
}

function isValidChannel(channel: unknown): channel is LiveChannel {
  if (!channel || typeof channel !== "object") {
    return false;
  }

  const candidate = channel as LiveChannel;
  return (
    typeof candidate.id === "string" &&
    candidate.id.length > 0 &&
    typeof candidate.name === "string" &&
    candidate.name.length > 0 &&
    (candidate.type === "hls" || candidate.type === "youtube-channel") &&
    typeof candidate.url === "string" &&
    candidate.url.length > 0
  );
}

function isUrlLike(value: string): boolean {
  return /^https?:\/\//i.test(value);
}

function buildChannelId(name: string): string {
  const normalized = name
    .trim()
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(/[^\p{L}\p{N}-]/gu, "")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "");

  return normalized || `channel-${Date.now()}`;
}

const streamStatusLabelMap: Record<StreamStatus, string> = {
  idle: "جاهز",
  live: "LIVE",
  buffering: "جارٍ التحميل",
  error: "خطأ"
};

const streamStatusClassMap: Record<StreamStatus, string> = {
  idle: "border-[#b9a779] bg-[#f3efe4] text-[#6b1f2a]",
  live: "border-[#2a7a43] bg-[#e9f7ee] text-[#145a2c]",
  buffering: "border-[#988561] bg-[#fff6e7] text-[#7a5b23]",
  error: "border-[#a84b58] bg-[#faecef] text-[#7d1f2d]"
};
