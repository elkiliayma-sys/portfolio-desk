import { useEffect, useState } from 'react';

const read = (): string => window.location.hash.replace(/^#/, '') || '/';

/** Minimal hash-based routing (#/ and #/workflow) that needs no external dependency. */
export const useHashRoute = (): string => {
  const [route, setRoute] = useState<string>(read());
  useEffect(() => {
    const onChange = () => {
      setRoute(read());
      window.scrollTo({ top: 0 }); // start each page at the top
    };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  return route;
};

export default useHashRoute;
