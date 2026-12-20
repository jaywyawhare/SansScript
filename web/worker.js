// Runs programs off the page's thread, so a long loop can be stopped by
// terminating the worker.
importScripts('sources.js', 'play.js', 'sansvm.js');
const ready = createPlayground(SansVM);
onmessage = async (e) => {
  const play = await ready;
  const started = performance.now();
  const result = play.run(e.data.source);
  result.ms = Math.round(performance.now() - started);
  postMessage(result);
};
ready.then(() => postMessage({ ready: true }));
