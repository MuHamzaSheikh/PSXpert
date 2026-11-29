import '@testing-library/jest-dom';

// Polyfills for browser environment in jsdom
if (typeof window !== 'undefined') {
  // Mock matchMedia
  window.matchMedia = window.matchMedia || function (query) {
    return {
      matches: false,
      media: query,
      onchange: null,
      addListener: function () {},
      removeListener: function () {},
      addEventListener: function () {},
      removeEventListener: function () {},
      dispatchEvent: function () {
        return false;
      },
    };
  };

  // Mock scrollIntoView
  Element.prototype.scrollIntoView = Element.prototype.scrollIntoView || function () {};
}
