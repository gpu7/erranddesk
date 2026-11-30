// CloudFront Function for erranddesk.com, runtime: cloudfront-js-2.0
// Uses only features listed for runtime 2.0 (const/let, for, for-in, endsWith, includes; no for...of).
// Event: VIEWER REQUEST on the distribution's Default (*) behavior.
// 1) Redirects retired city URLs (and www) to the hub page with a 301, keeping the query string.
// 2) Redirects www.erranddesk.com -> https://erranddesk.com (301), keeping path and query string.
// 3) Serves folder URLs from S3: "/guides/fax-prices/" -> "/guides/fax-prices/index.html",
//    and "/guides/fax-prices" (no dot, no trailing slash) -> "/guides/fax-prices/index.html".
const APEX = 'erranddesk.com';

const PATH_REDIRECTS = {
  '/gresham/': '/portland/',
  '/pearl-city/': '/honolulu/',
  '/waipahu/': '/honolulu/',
  '/east-honolulu/': '/honolulu/',
  '/edmond/': '/oklahoma-city/',
  '/newark/': '/wilmington/',
  '/middletown/': '/wilmington/',
  '/lakewood/': '/arvada/',
  '/auburn/': '/lewiston/',
  '/biloxi/': '/gulfport/'
};

function redirectKey(uri) {
  let p = uri;
  if (p.endsWith('/index.html')) {
    p = p.substring(0, p.length - 'index.html'.length);
  } else if (!p.endsWith('/') && !p.split('/').pop().includes('.')) {
    p = p + '/';
  }
  return p;
}

function buildQuery(qs) {
  const parts = [];
  for (const key in qs) {
    const p = qs[key];
    if (p.multiValue) {
      for (let i = 0; i < p.multiValue.length; i++) {
        const mv = p.multiValue[i];
        parts.push(mv.value === '' ? key : key + '=' + mv.value);
      }
    } else {
      parts.push(p.value === '' ? key : key + '=' + p.value);
    }
  }
  return parts.length ? '?' + parts.join('&') : '';
}

function handler(event) {
  const request = event.request;
  const host = request.headers.host ? request.headers.host.value.toLowerCase() : '';

  const dest = PATH_REDIRECTS[redirectKey(request.uri)];
  if (dest) {
    return {
      statusCode: 301,
      statusDescription: 'Moved Permanently',
      headers: { location: { value: 'https://' + APEX + dest + buildQuery(request.querystring) } }
    };
  }

  if (host === 'www.' + APEX) {
    return {
      statusCode: 301,
      statusDescription: 'Moved Permanently',
      headers: { location: { value: 'https://' + APEX + request.uri + buildQuery(request.querystring) } }
    };
  }

  const uri = request.uri;
  if (uri.endsWith('/')) {
    request.uri = uri + 'index.html';
  } else if (!uri.split('/').pop().includes('.')) {
    request.uri = uri + '/index.html';
  }
  return request;
}
