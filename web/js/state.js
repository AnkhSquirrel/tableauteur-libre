// The current search. `token` goes up with every search, so slow answers for
// an older word can tell they are stale and drop out.
export const state = { word: "", token: 0 };
