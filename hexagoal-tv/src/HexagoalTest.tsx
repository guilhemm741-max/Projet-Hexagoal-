import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

// Composition de test : vérifie la chaîne Remotion -> MP4.
export const HexagoalTest: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const scale = spring({frame, fps, config: {damping: 14}});
  const lineWidth = interpolate(frame, [15, 45], [0, 640], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const subOpacity = interpolate(frame, [40, 60], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={{background: 'radial-gradient(circle at 50% 40%, #12305a 0%, #050b16 70%)', justifyContent: 'center', alignItems: 'center', fontFamily: 'sans-serif'}}>
      <div style={{transform: `scale(${scale})`, color: 'white', fontSize: 150, fontWeight: 900, letterSpacing: 6}}>HEXAGOAL</div>
      <div style={{width: lineWidth, height: 8, background: '#f5c400', margin: '30px 0'}} />
      <div style={{opacity: subOpacity, color: '#f5c400', fontSize: 90, fontWeight: 700, letterSpacing: 30}}>TV</div>
    </AbsoluteFill>
  );
};
