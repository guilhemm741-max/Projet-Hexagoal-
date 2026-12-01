import {Composition} from 'remotion';
import {HexagoalTest} from './HexagoalTest';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="HexagoalTest"
      component={HexagoalTest}
      durationInFrames={120}
      fps={30}
      width={1080}
      height={1920}
    />
  );
};
