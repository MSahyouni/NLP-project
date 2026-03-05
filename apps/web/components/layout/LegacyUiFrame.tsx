type LegacyUiFrameProps = {
  src?: string;
};

export function LegacyUiFrame({ src = '/legacy-ui/index.html' }: LegacyUiFrameProps) {
  return (
    <iframe
      src={src}
      title="Basir OSINT UI"
      style={{ width: '100%', height: '100vh', border: '0' }}
    />
  );
}
