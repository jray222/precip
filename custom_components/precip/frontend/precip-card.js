function t(t,e,i,s){var r,n=arguments.length,a=n<3?e:null===s?s=Object.getOwnPropertyDescriptor(e,i):s;if("object"==typeof Reflect&&"function"==typeof Reflect.decorate)a=Reflect.decorate(t,e,i,s);else for(var o=t.length-1;o>=0;o--)(r=t[o])&&(a=(n<3?r(a):n>3?r(e,i,a):r(e,i))||a);return n>3&&a&&Object.defineProperty(e,i,a),a}"function"==typeof SuppressedError&&SuppressedError;const e=globalThis,i=e.ShadowRoot&&(void 0===e.ShadyCSS||e.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,s=Symbol(),r=new WeakMap;let n=class{constructor(t,e,i){if(this._$cssResult$=!0,i!==s)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o;const e=this.t;if(i&&void 0===t){const i=void 0!==e&&1===e.length;i&&(t=r.get(e)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),i&&r.set(e,t))}return t}toString(){return this.cssText}};const a=(t,...e)=>{const i=1===t.length?t[0]:e.reduce((e,i,s)=>e+(t=>{if(!0===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(i)+t[s+1],t[0]);return new n(i,t,s)},o=i?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const i of t.cssRules)e+=i.cssText;return(t=>new n("string"==typeof t?t:t+"",void 0,s))(e)})(t):t,{is:l,defineProperty:c,getOwnPropertyDescriptor:d,getOwnPropertyNames:p,getOwnPropertySymbols:h,getPrototypeOf:u}=Object,g=globalThis,f=g.trustedTypes,b=f?f.emptyScript:"",m=g.reactiveElementPolyfillSupport,v=(t,e)=>t,_={toAttribute(t,e){switch(e){case Boolean:t=t?b:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t)}return t},fromAttribute(t,e){let i=t;switch(e){case Boolean:i=null!==t;break;case Number:i=null===t?null:Number(t);break;case Object:case Array:try{i=JSON.parse(t)}catch(t){i=null}}return i}},y=(t,e)=>!l(t,e),$={attribute:!0,type:String,converter:_,reflect:!1,useDefault:!1,hasChanged:y};Symbol.metadata??=Symbol("metadata"),g.litPropertyMetadata??=new WeakMap;let x=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=$){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){const i=Symbol(),s=this.getPropertyDescriptor(t,i,e);void 0!==s&&c(this.prototype,t,s)}}static getPropertyDescriptor(t,e,i){const{get:s,set:r}=d(this.prototype,t)??{get(){return this[e]},set(t){this[e]=t}};return{get:s,set(e){const n=s?.call(this);r?.call(this,e),this.requestUpdate(t,n,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??$}static _$Ei(){if(this.hasOwnProperty(v("elementProperties")))return;const t=u(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(v("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(v("properties"))){const t=this.properties,e=[...p(t),...h(t)];for(const i of e)this.createProperty(i,t[i])}const t=this[Symbol.metadata];if(null!==t){const e=litPropertyMetadata.get(t);if(void 0!==e)for(const[t,i]of e)this.elementProperties.set(t,i)}this._$Eh=new Map;for(const[t,e]of this.elementProperties){const i=this._$Eu(t,e);void 0!==i&&this._$Eh.set(i,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){const e=[];if(Array.isArray(t)){const i=new Set(t.flat(1/0).reverse());for(const t of i)e.unshift(o(t))}else void 0!==t&&e.push(o(t));return e}static _$Eu(t,e){const i=e.attribute;return!1===i?void 0:"string"==typeof i?i:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){const t=new Map,e=this.constructor.elementProperties;for(const i of e.keys())this.hasOwnProperty(i)&&(t.set(i,this[i]),delete this[i]);t.size>0&&(this._$Ep=t)}createRenderRoot(){const t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return((t,s)=>{if(i)t.adoptedStyleSheets=s.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const i of s){const s=document.createElement("style"),r=e.litNonce;void 0!==r&&s.setAttribute("nonce",r),s.textContent=i.cssText,t.appendChild(s)}})(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,i){this._$AK(t,i)}_$ET(t,e){const i=this.constructor.elementProperties.get(t),s=this.constructor._$Eu(t,i);if(void 0!==s&&!0===i.reflect){const r=(void 0!==i.converter?.toAttribute?i.converter:_).toAttribute(e,i.type);this._$Em=t,null==r?this.removeAttribute(s):this.setAttribute(s,r),this._$Em=null}}_$AK(t,e){const i=this.constructor,s=i._$Eh.get(t);if(void 0!==s&&this._$Em!==s){const t=i.getPropertyOptions(s),r="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:_;this._$Em=s;const n=r.fromAttribute(e,t.type);this[s]=n??this._$Ej?.get(s)??n,this._$Em=null}}requestUpdate(t,e,i,s=!1,r){if(void 0!==t){const n=this.constructor;if(!1===s&&(r=this[t]),i??=n.getPropertyOptions(t),!((i.hasChanged??y)(r,e)||i.useDefault&&i.reflect&&r===this._$Ej?.get(t)&&!this.hasAttribute(n._$Eu(t,i))))return;this.C(t,e,i)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(t,e,{useDefault:i,reflect:s,wrapped:r},n){i&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,n??e??this[t]),!0!==r||void 0!==n)||(this._$AL.has(t)||(this.hasUpdated||i||(e=void 0),this._$AL.set(t,e)),!0===s&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,e]of this._$Ep)this[t]=e;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,i]of t){const{wrapped:t}=i,s=this[e];!0!==t||this._$AL.has(e)||void 0===s||this.C(e,void 0,i,s)}}let t=!1;const e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(e){throw t=!1,this._$EM(),e}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(t){}firstUpdated(t){}};x.elementStyles=[],x.shadowRootOptions={mode:"open"},x[v("elementProperties")]=new Map,x[v("finalized")]=new Map,m?.({ReactiveElement:x}),(g.reactiveElementVersions??=[]).push("2.1.2");const w=globalThis,k=t=>t,A=w.trustedTypes,S=A?A.createPolicy("lit-html",{createHTML:t=>t}):void 0,E="$lit$",z=`lit$${Math.random().toFixed(9).slice(2)}$`,C="?"+z,N=`<${C}>`,P=document,U=()=>P.createComment(""),M=t=>null===t||"object"!=typeof t&&"function"!=typeof t,O=Array.isArray,T="[ \t\n\f\r]",R=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,H=/-->/g,I=/>/g,j=RegExp(`>|${T}(?:([^\\s"'>=/]+)(${T}*=${T}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),B=/'/g,D=/"/g,L=/^(?:script|style|textarea|title)$/i,W=t=>(e,...i)=>({_$litType$:t,strings:e,values:i}),F=W(1),q=W(2),K=Symbol.for("lit-noChange"),V=Symbol.for("lit-nothing"),Z=new WeakMap,J=P.createTreeWalker(P,129);function G(t,e){if(!O(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==S?S.createHTML(e):e}const Q=(t,e)=>{const i=t.length-1,s=[];let r,n=2===e?"<svg>":3===e?"<math>":"",a=R;for(let e=0;e<i;e++){const i=t[e];let o,l,c=-1,d=0;for(;d<i.length&&(a.lastIndex=d,l=a.exec(i),null!==l);)d=a.lastIndex,a===R?"!--"===l[1]?a=H:void 0!==l[1]?a=I:void 0!==l[2]?(L.test(l[2])&&(r=RegExp("</"+l[2],"g")),a=j):void 0!==l[3]&&(a=j):a===j?">"===l[0]?(a=r??R,c=-1):void 0===l[1]?c=-2:(c=a.lastIndex-l[2].length,o=l[1],a=void 0===l[3]?j:'"'===l[3]?D:B):a===D||a===B?a=j:a===H||a===I?a=R:(a=j,r=void 0);const p=a===j&&t[e+1].startsWith("/>")?" ":"";n+=a===R?i+N:c>=0?(s.push(o),i.slice(0,c)+E+i.slice(c)+z+p):i+z+(-2===c?e:p)}return[G(t,n+(t[i]||"<?>")+(2===e?"</svg>":3===e?"</math>":"")),s]};class X{constructor({strings:t,_$litType$:e},i){let s;this.parts=[];let r=0,n=0;const a=t.length-1,o=this.parts,[l,c]=Q(t,e);if(this.el=X.createElement(l,i),J.currentNode=this.el.content,2===e||3===e){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes)}for(;null!==(s=J.nextNode())&&o.length<a;){if(1===s.nodeType){if(s.hasAttributes())for(const t of s.getAttributeNames())if(t.endsWith(E)){const e=c[n++],i=s.getAttribute(t).split(z),a=/([.?@])?(.*)/.exec(e);o.push({type:1,index:r,name:a[2],strings:i,ctor:"."===a[1]?st:"?"===a[1]?rt:"@"===a[1]?nt:it}),s.removeAttribute(t)}else t.startsWith(z)&&(o.push({type:6,index:r}),s.removeAttribute(t));if(L.test(s.tagName)){const t=s.textContent.split(z),e=t.length-1;if(e>0){s.textContent=A?A.emptyScript:"";for(let i=0;i<e;i++)s.append(t[i],U()),J.nextNode(),o.push({type:2,index:++r});s.append(t[e],U())}}}else if(8===s.nodeType)if(s.data===C)o.push({type:2,index:r});else{let t=-1;for(;-1!==(t=s.data.indexOf(z,t+1));)o.push({type:7,index:r}),t+=z.length-1}r++}}static createElement(t,e){const i=P.createElement("template");return i.innerHTML=t,i}}function Y(t,e,i=t,s){if(e===K)return e;let r=void 0!==s?i._$Co?.[s]:i._$Cl;const n=M(e)?void 0:e._$litDirective$;return r?.constructor!==n&&(r?._$AO?.(!1),void 0===n?r=void 0:(r=new n(t),r._$AT(t,i,s)),void 0!==s?(i._$Co??=[])[s]=r:i._$Cl=r),void 0!==r&&(e=Y(t,r._$AS(t,e.values),r,s)),e}class tt{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:e},parts:i}=this._$AD,s=(t?.creationScope??P).importNode(e,!0);J.currentNode=s;let r=J.nextNode(),n=0,a=0,o=i[0];for(;void 0!==o;){if(n===o.index){let e;2===o.type?e=new et(r,r.nextSibling,this,t):1===o.type?e=new o.ctor(r,o.name,o.strings,this,t):6===o.type&&(e=new at(r,this,t)),this._$AV.push(e),o=i[++a]}n!==o?.index&&(r=J.nextNode(),n++)}return J.currentNode=P,s}p(t){let e=0;for(const i of this._$AV)void 0!==i&&(void 0!==i.strings?(i._$AI(t,i,e),e+=i.strings.length-2):i._$AI(t[e])),e++}}class et{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,i,s){this.type=2,this._$AH=V,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=i,this.options=s,this._$Cv=s?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode;const e=this._$AM;return void 0!==e&&11===t?.nodeType&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=Y(this,t,e),M(t)?t===V||null==t||""===t?(this._$AH!==V&&this._$AR(),this._$AH=V):t!==this._$AH&&t!==K&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):(t=>O(t)||"function"==typeof t?.[Symbol.iterator])(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==V&&M(this._$AH)?this._$AA.nextSibling.data=t:this.T(P.createTextNode(t)),this._$AH=t}$(t){const{values:e,_$litType$:i}=t,s="number"==typeof i?this._$AC(t):(void 0===i.el&&(i.el=X.createElement(G(i.h,i.h[0]),this.options)),i);if(this._$AH?._$AD===s)this._$AH.p(e);else{const t=new tt(s,this),i=t.u(this.options);t.p(e),this.T(i),this._$AH=t}}_$AC(t){let e=Z.get(t.strings);return void 0===e&&Z.set(t.strings,e=new X(t)),e}k(t){O(this._$AH)||(this._$AH=[],this._$AR());const e=this._$AH;let i,s=0;for(const r of t)s===e.length?e.push(i=new et(this.O(U()),this.O(U()),this,this.options)):i=e[s],i._$AI(r),s++;s<e.length&&(this._$AR(i&&i._$AB.nextSibling,s),e.length=s)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){const e=k(t).nextSibling;k(t).remove(),t=e}}setConnected(t){void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t))}}class it{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,i,s,r){this.type=1,this._$AH=V,this._$AN=void 0,this.element=t,this.name=e,this._$AM=s,this.options=r,i.length>2||""!==i[0]||""!==i[1]?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=V}_$AI(t,e=this,i,s){const r=this.strings;let n=!1;if(void 0===r)t=Y(this,t,e,0),n=!M(t)||t!==this._$AH&&t!==K,n&&(this._$AH=t);else{const s=t;let a,o;for(t=r[0],a=0;a<r.length-1;a++)o=Y(this,s[i+a],e,a),o===K&&(o=this._$AH[a]),n||=!M(o)||o!==this._$AH[a],o===V?t=V:t!==V&&(t+=(o??"")+r[a+1]),this._$AH[a]=o}n&&!s&&this.j(t)}j(t){t===V?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}}class st extends it{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===V?void 0:t}}class rt extends it{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==V)}}class nt extends it{constructor(t,e,i,s,r){super(t,e,i,s,r),this.type=5}_$AI(t,e=this){if((t=Y(this,t,e,0)??V)===K)return;const i=this._$AH,s=t===V&&i!==V||t.capture!==i.capture||t.once!==i.once||t.passive!==i.passive,r=t!==V&&(i===V||s);s&&this.element.removeEventListener(this.name,this,i),r&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}}class at{constructor(t,e,i){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(t){Y(this,t)}}const ot=w.litHtmlPolyfillSupport;ot?.(X,et),(w.litHtmlVersions??=[]).push("3.3.3");const lt=globalThis;class ct extends x{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=((t,e,i)=>{const s=i?.renderBefore??e;let r=s._$litPart$;if(void 0===r){const t=i?.renderBefore??null;s._$litPart$=r=new et(e.insertBefore(U(),t),t,void 0,i??{})}return r._$AI(t),r})(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return K}}ct._$litElement$=!0,ct.finalized=!0,lt.litElementHydrateSupport?.({LitElement:ct});const dt=lt.litElementPolyfillSupport;dt?.({LitElement:ct}),(lt.litElementVersions??=[]).push("4.2.2");const pt=t=>(e,i)=>{void 0!==i?i.addInitializer(()=>{customElements.define(t,e)}):customElements.define(t,e)},ht={attribute:!0,type:String,converter:_,reflect:!1,hasChanged:y},ut=(t=ht,e,i)=>{const{kind:s,metadata:r}=i;let n=globalThis.litPropertyMetadata.get(r);if(void 0===n&&globalThis.litPropertyMetadata.set(r,n=new Map),"setter"===s&&((t=Object.create(t)).wrapped=!0),n.set(i.name,t),"accessor"===s){const{name:s}=i;return{set(i){const r=e.get.call(this);e.set.call(this,i),this.requestUpdate(s,r,t,!0,i)},init(e){return void 0!==e&&this.C(s,void 0,t,e),e}}}if("setter"===s){const{name:s}=i;return function(i){const r=this[s];e.call(this,i),this.requestUpdate(s,r,t,!0,i)}}throw Error("Unsupported decorator location: "+s)};function gt(t){return(e,i)=>"object"==typeof i?ut(t,e,i):((t,e,i)=>{const s=e.hasOwnProperty(i);return e.constructor.createProperty(i,t),s?Object.getOwnPropertyDescriptor(e,i):void 0})(t,e,i)}function ft(t){return gt({...t,state:!0,attribute:!1})}let bt=class extends ct{constructor(){super(...arguments),this.cameraEntityId="camera.precip",this.cacheBust="",this._paused=!1,this._frozenDataUrl=null,this._imgError=!1}static{this.styles=a`
    :host {
      display: block;
    }
    .radar-wrap {
      position: relative;
      width: 100%;
      max-width: 520px;
      margin: 0 auto;
      aspect-ratio: 1 / 1;
      border-radius: 12px;
      overflow: hidden;
      background: #0f172a;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.25));
    }
    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .controls {
      position: absolute;
      right: 10px;
      bottom: 10px;
      display: flex;
      gap: 6px;
    }
    button {
      background: rgba(15, 23, 42, 0.84);
      color: #f8fafc;
      border: 1px solid rgba(148, 163, 184, 0.35);
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      backdrop-filter: blur(4px);
    }
    button:hover {
      background: rgba(30, 41, 59, 0.95);
    }
    .placeholder {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 100%;
      color: #94a3b8;
      font-size: 13px;
      text-align: center;
      padding: 16px;
    }
  `}_cameraUrl(){if(!this.hass||!this.cameraEntityId.startsWith("camera."))return null;const t=this.hass.states[this.cameraEntityId];if(!t)return null;const e=t.attributes.entity_picture;if(!e||"string"!=typeof e)return null;if(!e.startsWith("/")||e.startsWith("//"))return null;const i=e.includes("?")?"&":"?";return`${e}${i}cb=${encodeURIComponent(this.cacheBust||t.last_updated||"1")}`}_togglePause(){if(this._paused)this._paused=!1,this._frozenDataUrl=null;else{const t=this.renderRoot.querySelector("img");if(t&&t.complete&&t.naturalWidth>0){const e=document.createElement("canvas");e.width=t.naturalWidth,e.height=t.naturalHeight;const i=e.getContext("2d");if(i)try{i.drawImage(t,0,0),this._frozenDataUrl=e.toDataURL("image/png")}catch{this._frozenDataUrl=null}}this._paused=!0}}render(){const t=this._cameraUrl();if(!t||this._imgError)return F`
        <div class="radar-wrap">
          <div class="placeholder">Radar imagery unavailable</div>
        </div>
      `;const e=this._paused&&this._frozenDataUrl?this._frozenDataUrl:t;return F`
      <div class="radar-wrap">
        <img
          src=${e}
          alt="Precip animated radar and forecast loop"
          @error=${()=>{this._imgError=!0}}
          @load=${()=>{this._imgError=!1}}
        />
        <div class="controls">
          <button type="button" @click=${this._togglePause}>
            ${this._paused?"▶ Play loop":"⏸ Pause"}
          </button>
        </div>
      </div>
    `}};t([gt({attribute:!1})],bt.prototype,"hass",void 0),t([gt({type:String})],bt.prototype,"cameraEntityId",void 0),t([gt({type:String})],bt.prototype,"cacheBust",void 0),t([ft()],bt.prototype,"_paused",void 0),t([ft()],bt.prototype,"_frozenDataUrl",void 0),t([ft()],bt.prototype,"_imgError",void 0),bt=t([pt("precip-radar-loop")],bt);const mt=.621371192237334;function vt(t,e,i,s){if(null==t||void 0===e||!Number.isFinite(Number(e)))return s||"Stationary";const r=Number(e);if(r<2)return"Stationary";const n=null!=(a=t)&&Number.isFinite(Number(a))?["N","NE","E","SE","S","SW","W","NW"][Math.floor(((Number(a)%360+360)%360+22.5)/45)%8]:"";var a;return"imperial"===i?`${n} ${Math.round(r*mt)} mph`:`${n} ${Math.round(r)} km/h`}function _t(t){if(!t)return"—";const e=new Date(t);return Number.isNaN(e.getTime())?"—":e.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}let yt=class extends ct{constructor(){super(...arguments),this.providers=[]}static{this.styles=a`
    :host {
      display: block;
    }
    .sources-wrap {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 500;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.25));
      background: var(
        --secondary-background-color,
        rgba(148, 163, 184, 0.08)
      );
      color: var(--primary-text-color, #0f172a);
    }
    .chip.agrees {
      border-color: rgba(34, 197, 94, 0.45);
    }
    .chip.disagrees {
      border-color: rgba(245, 158, 11, 0.55);
    }
    .chip.offline {
      border-color: rgba(239, 68, 68, 0.45);
      opacity: 0.8;
    }
    .badge {
      font-weight: 700;
    }
    .badge.ok {
      color: #16a34a;
    }
    .badge.no {
      color: #d97706;
    }
    .badge.off {
      color: #dc2626;
    }
    .time {
      color: var(--secondary-text-color, #64748b);
      font-size: 10px;
    }
  `}render(){return this.providers&&0!==this.providers.length?F`
      <div class="sources-wrap">
        ${this.providers.map(t=>{const e="online"!==t.status,i=e?"offline":!1===t.agrees?"disagrees":"agrees",s=e?"⚠":!1===t.agrees?"✗":"✓",r=e?"off":!1===t.agrees?"no":"ok",n=t.last_frame?_t(t.last_frame):"offline";return F`
            <span class="chip ${i}" title="${t.name}: ${e?"offline":!1===t.agrees?"disagrees":"agrees"}">
              <span class="badge ${r}">${s}</span>
              <span>${t.name}</span>
              <span class="time">· ${n}</span>
            </span>
          `})}
      </div>
    `:V}};t([gt({attribute:!1})],yt.prototype,"providers",void 0),yt=t([pt("precip-sources-strip")],yt);let $t=class extends ct{constructor(){super(...arguments),this.timeline=[],this.etaMinutes=null,this.endTimeIso=null}static{this.styles=a`
    :host {
      display: block;
    }
    .timeline-container {
      background: var(
        --secondary-background-color,
        rgba(148, 163, 184, 0.08)
      );
      border-radius: 10px;
      padding: 10px 12px;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
    }
    .top-labels {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
      margin-bottom: 6px;
      font-weight: 500;
    }
    .bar {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(18px, 1fr));
      gap: 3px;
      height: 22px;
      align-items: stretch;
    }
    .slot {
      border-radius: 4px;
      position: relative;
      transition: transform 0.15s ease;
    }
    .slot.int-none {
      background: rgba(148, 163, 184, 0.22);
    }
    .slot.int-light {
      background: #4ade80;
    }
    .slot.int-moderate {
      background: #facc15;
    }
    .slot.int-heavy {
      background: #f97316;
    }
    .slot.int-severe {
      background: #ef4444;
    }
    .slot.now-marker {
      outline: 2px solid var(--primary-text-color, #0f172a);
      outline-offset: 1px;
    }
    .ticks {
      display: flex;
      justify-content: space-between;
      margin-top: 6px;
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 6px;
      font-size: 10px;
      color: var(--secondary-text-color, #64748b);
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 2px;
      margin-right: 3px;
      vertical-align: middle;
    }
  `}render(){const t=this.timeline&&this.timeline.length>0?this.timeline.slice(0,9):Array.from({length:9},(t,e)=>({time:"",offset_min:15*e,intensity:"none",dbz:0})),e=null!==this.etaMinutes&&this.etaMinutes>0?`Arrives +${this.etaMinutes}m`:0===this.etaMinutes?"Overhead now":"Next 2 hours",i=this.endTimeIso?`Ends ~${_t(this.endTimeIso)}`:"+120m";return F`
      <div class="timeline-container">
        <div class="top-labels">
          <span>Now</span>
          <span>${e}</span>
          <span>${i}</span>
        </div>
        <div class="bar" role="list" aria-label="2-hour precipitation forecast timeline">
          ${t.map((t,e)=>{const i=["none","light","moderate","heavy","severe"].includes(t.intensity)?t.intensity:"none";return F`
              <div
                role="listitem"
                class="slot int-${i} ${0===e?"now-marker":""}"
                title="+${t.offset_min}m: ${i} (${t.dbz} dBZ)"
              ></div>
            `})}
        </div>
        <div class="ticks">
          <span>0m</span>
          <span>+30m</span>
          <span>+60m</span>
          <span>+90m</span>
          <span>+120m</span>
        </div>
        <div class="legend">
          <span><i class="dot" style="background:#4ade80"></i>Light</span>
          <span><i class="dot" style="background:#facc15"></i>Moderate</span>
          <span><i class="dot" style="background:#f97316"></i>Heavy</span>
          <span><i class="dot" style="background:#ef4444"></i>Severe</span>
        </div>
      </div>
    `}};t([gt({attribute:!1})],$t.prototype,"timeline",void 0),t([gt({type:Number})],$t.prototype,"etaMinutes",void 0),t([gt({type:String})],$t.prototype,"endTimeIso",void 0),$t=t([pt("precip-timeline-bar")],$t);let xt=class extends ct{constructor(){super(...arguments),this._config={type:"custom:precip-card"}}static{this.styles=a`
    .editor-grid {
      display: grid;
      gap: 12px;
      padding: 8px 0;
    }
    label {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 14px;
      color: var(--primary-text-color);
      gap: 12px;
    }
    input[type="text"],
    select {
      flex: 1;
      max-width: 240px;
      padding: 6px 10px;
      border-radius: 6px;
      border: 1px solid var(--divider-color, #cbd5e1);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    input[type="checkbox"] {
      width: 18px;
      height: 18px;
    }
  `}setConfig(t){this._config={...t}}_updateField(t,e){this._config={...this._config,[t]:e},this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this._config},bubbles:!0,composed:!0}))}render(){return F`
      <div class="editor-grid">
        <label>
          <span>Status entity</span>
          <input
            type="text"
            .value=${this._config.entity||"sensor.precip_status"}
            @change=${t=>this._updateField("entity",t.target.value.trim()||"sensor.precip_status")}
          />
        </label>
        <label>
          <span>Distance &amp; speed units</span>
          <select
            .value=${this._config.units||"auto"}
            @change=${t=>this._updateField("units",t.target.value)}
          >
            <option value="auto" ?selected=${"auto"===(this._config.units||"auto")}>
              Auto (follow integration / HA)
            </option>
            <option value="imperial" ?selected=${"imperial"===this._config.units}>
              Miles (mi / mph)
            </option>
            <option value="metric" ?selected=${"metric"===this._config.units}>
              Kilometers (km / km/h)
            </option>
          </select>
        </label>
        <label>
          <span>Compact mode (header + timeline + facts only)</span>
          <input
            type="checkbox"
            .checked=${Boolean(this._config.compact)}
            @change=${t=>this._updateField("compact",t.target.checked)}
          />
        </label>
        <label>
          <span>Show radar loop</span>
          <input
            type="checkbox"
            .checked=${!1!==this._config.show_radar}
            @change=${t=>this._updateField("show_radar",t.target.checked)}
          />
        </label>
        <label>
          <span>Show lightning tracking &amp; probability</span>
          <input
            type="checkbox"
            .checked=${!1!==this._config.show_lightning}
            @change=${t=>this._updateField("show_lightning",t.target.checked)}
          />
        </label>
        <label>
          <span>Show radar sources strip</span>
          <input
            type="checkbox"
            .checked=${!1!==this._config.show_sources}
            @change=${t=>this._updateField("show_sources",t.target.checked)}
          />
        </label>
      </div>
    `}};t([gt({attribute:!1})],xt.prototype,"hass",void 0),t([ft()],xt.prototype,"_config",void 0),xt=t([pt("precip-card-editor")],xt);const wt={hail:{icon:"🧊",label:"Hail"},wind:{icon:"💨",label:"Wind"},heavy_rain:{icon:"🌧️",label:"Heavy rain"},flooding:{icon:"🌊",label:"Flooding"},lightning:{icon:"⚡",label:"Lightning"},snow:{icon:"❄️",label:"Snow"},ice:{icon:"🧊",label:"Ice"},tornado:{icon:"🌪️",label:"Tornado"}};function kt(){return q`
    <svg width="36" height="36" viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <path d="M18 42h24a11 11 0 0 0 1.2-21.9A15 15 0 0 0 14.5 23 10 10 0 0 0 18 42Z" fill="#38bdf8"/>
      <line x1="18" y1="47" x2="15" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="27" y1="47" x2="24" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="36" y1="47" x2="33" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <circle cx="48" cy="46" r="11" fill="#0f172a" stroke="#f8fafc" stroke-width="2.5"/>
      <polyline points="48,40 48,46 52,49" stroke="#fbbf24" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
  `}let At=class extends ct{constructor(){super(...arguments),this.panelMode=!1,this._config={type:"custom:precip-card",compact:!1,show_radar:!0,show_sources:!0,show_lightning:!0,units:"auto"},this._expandedAlertIdx=null,this._aiExpanded=!0,this._busy=!1,this._unitOverride=null}static getConfigElement(){return document.createElement("precip-card-editor")}static getStubConfig(){return{type:"custom:precip-card",entity:"sensor.precip_status",compact:!1,show_radar:!0,show_sources:!0,show_lightning:!0,units:"auto"}}setConfig(t){if(!t)throw new Error("Invalid Precip card configuration");this._config={type:t.type||"custom:precip-card",entity:t.entity,compact:Boolean(t.compact),show_radar:!1!==t.show_radar,show_sources:!1!==t.show_sources,show_lightning:!1!==t.show_lightning,units:t.units||"auto"},this._loadUnitOverride()}_unitStorageKey(){return`precip_card_units:${this._config.entity||"default"}`}_loadUnitOverride(){try{const t=window.localStorage?.getItem(this._unitStorageKey());this._unitOverride="imperial"===t||"metric"===t?t:null}catch{this._unitOverride=null}}_setUnitOverride(t){this._unitOverride=t;try{window.localStorage?.setItem(this._unitStorageKey(),t)}catch{}}_resolveUnitSystem(t){return this._unitOverride?this._unitOverride:"imperial"===this._config.units||"metric"===this._config.units?this._config.units:"imperial"===t.unit_system||"metric"===t.unit_system?t.unit_system:"mi"===this.hass?.config?.unit_system?.length?"imperial":"metric"}getCardSize(){return this._config.compact?4:8}static{this.styles=a`
    :host {
      display: block;
    }
    .card {
      background: var(--ha-card-background, var(--card-background-color, #ffffff));
      color: var(--primary-text-color, #0f172a);
      border-radius: var(--ha-card-border-radius, 14px);
      border: 1px solid var(--ha-card-border-color, var(--divider-color, rgba(148, 163, 184, 0.22)));
      box-shadow: var(--ha-card-box-shadow, none);
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      box-sizing: border-box;
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }
    .brand-status {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }
    .status-title {
      font-size: 20px;
      font-weight: 700;
      line-height: 1.2;
      margin: 0;
    }
    .status-sub {
      font-size: 12px;
      color: var(--secondary-text-color, #64748b);
      margin-top: 2px;
    }
    .sev-pill {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      color: #ffffff;
      white-space: nowrap;
    }
    .sev-0,
    .sev-1 {
      background: #16a34a;
    }
    .sev-2 {
      background: #2563eb;
    }
    .sev-3 {
      background: #d97706;
    }
    .sev-4 {
      background: #ea580c;
    }
    .sev-5 {
      background: #dc2626;
    }
    .nws-banner {
      border-radius: 10px;
      padding: 10px 12px;
      color: #ffffff;
      cursor: pointer;
    }
    .nws-banner.warning {
      background: linear-gradient(135deg, #dc2626, #991b1b);
    }
    .nws-banner.watch {
      background: linear-gradient(135deg, #ea580c, #c2410c);
    }
    .nws-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      font-size: 13px;
    }
    .nws-desc {
      margin-top: 8px;
      font-size: 12px;
      line-height: 1.4;
      white-space: pre-line;
      border-top: 1px solid rgba(255, 255, 255, 0.25);
      padding-top: 8px;
    }
    .nws-link {
      display: inline-block;
      margin-top: 6px;
      color: #fef08a;
      font-weight: 600;
      text-decoration: underline;
    }
    .facts-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    @media (min-width: 600px) {
      .facts-grid {
        grid-template-columns: repeat(4, minmax(0, 1fr));
      }
    }
    .fact-tile {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      border-radius: 10px;
      padding: 10px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .fact-label {
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--secondary-text-color, #64748b);
      font-weight: 600;
    }
    .fact-val {
      font-size: 15px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .fact-meta {
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
    }
    .hazards-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .hazard-chip {
      font-size: 11px;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 999px;
      background: rgba(245, 158, 11, 0.16);
      color: var(--primary-text-color);
      border: 1px solid rgba(245, 158, 11, 0.35);
    }
    .ai-box {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      border-radius: 10px;
      padding: 10px 12px;
    }
    .ai-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      cursor: pointer;
      user-select: none;
      font-size: 12px;
      font-weight: 600;
      color: var(--secondary-text-color, #64748b);
    }
    .ai-headline {
      margin-top: 6px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1.35;
    }
    .ai-details {
      margin-top: 4px;
      font-size: 13px;
      color: var(--secondary-text-color, #64748b);
      line-height: 1.4;
    }
    .footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      padding-top: 6px;
      border-top: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      font-size: 12px;
      color: var(--secondary-text-color, #64748b);
    }
    .btn-row {
      display: flex;
      gap: 8px;
    }
    button.action-btn {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.12));
      color: var(--primary-text-color, #0f172a);
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.3));
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    button.action-btn:hover {
      border-color: var(--primary-color, #0ea5e9);
    }
    button.action-btn:disabled {
      opacity: 0.5;
      cursor: default;
    }
    .header-right {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .unit-toggle {
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.35));
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.1));
      padding: 2px;
      gap: 2px;
    }
    .unit-btn {
      border: none;
      background: transparent;
      color: var(--secondary-text-color, #64748b);
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 999px;
      cursor: pointer;
      line-height: 1.2;
    }
    .unit-btn.active {
      background: var(--primary-color, #0ea5e9);
      color: #ffffff;
    }
    .lightning-box {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.22));
      border-radius: 10px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .lightning-box.active {
      border-color: rgba(245, 158, 11, 0.55);
      background: rgba(245, 158, 11, 0.09);
    }
    .lightning-box.alert {
      border-color: rgba(239, 68, 68, 0.65);
      background: rgba(239, 68, 68, 0.1);
    }
    .lightning-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .lightning-title {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      font-weight: 700;
    }
    .lightning-risk-pill {
      font-size: 11px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
      text-transform: capitalize;
    }
    .risk-none {
      background: rgba(148, 163, 184, 0.18);
      color: var(--secondary-text-color, #64748b);
    }
    .risk-low {
      background: rgba(34, 197, 94, 0.18);
      color: #16a34a;
    }
    .risk-moderate {
      background: rgba(245, 158, 11, 0.2);
      color: #d97706;
    }
    .risk-high {
      background: rgba(234, 88, 12, 0.22);
      color: #ea580c;
    }
    .risk-extreme {
      background: rgba(220, 38, 38, 0.22);
      color: #dc2626;
    }
    .lightning-bar-track {
      height: 6px;
      border-radius: 999px;
      background: rgba(148, 163, 184, 0.22);
      overflow: hidden;
    }
    .lightning-bar-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.3s ease;
    }
    .lightning-stats {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      font-size: 12px;
      color: var(--primary-text-color);
    }
    .lightning-stat-muted {
      color: var(--secondary-text-color, #64748b);
    }
    .lightning-alert-tag {
      display: inline-block;
      padding: 1px 6px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      background: #dc2626;
      color: #ffffff;
      margin-left: 4px;
    }
    .compass-arrow {
      display: inline-block;
      font-size: 15px;
      line-height: 1;
    }
  `}_findStatusEntity(){if(!this.hass)return;if(this._config.entity&&this.hass.states[this._config.entity])return this.hass.states[this._config.entity];if(this.hass.states["sensor.precip_status"])return this.hass.states["sensor.precip_status"];const t=Object.keys(this.hass.states).find(t=>t.startsWith("sensor.precip_")&&t.endsWith("_status"));return t?this.hass.states[t]:void 0}_statusBannerText(t,e){const i="snow"===e.precip_type?"Snow":"freezing_rain"===e.precip_type?"Freezing rain":"mix"===e.precip_type?"Wintry mix":"Rain";if("raining"===t){return`${"Rain"===i?"Raining":i}${e.end_time?` · ends ~${_t(e.end_time)}`:""}`}if("approaching"===t){return`${i} in ~${e.eta??15} min`}return"All clear"}async _handleRefresh(){if(this.hass&&!this._busy){this._busy=!0;try{await this.hass.callService("precip","analyze_now",{force_ai:!1})}finally{setTimeout(()=>{this._busy=!1},1e3)}}}async _handleSnoozeToggle(t){if(this.hass&&!this._busy){this._busy=!0;try{t?await this.hass.callService("precip","unsnooze",{}):await this.hass.callService("precip","snooze",{duration:3})}finally{setTimeout(()=>{this._busy=!1},600)}}}_renderNwsBanner(t){return t&&0!==t.length?F`
      ${t.map((t,e)=>{const i=Boolean(t.is_warning||t.event&&t.event.toLowerCase().includes("warning")),s=this._expandedAlertIdx===e||this.panelMode,r=function(t){if(!t||"string"!=typeof t)return null;try{const e=new URL(t),i=e.hostname.toLowerCase();if("https:"===e.protocol&&("weather.gov"===i||i.endsWith(".weather.gov")))return e.toString()}catch{return null}return null}(t.url),n=t.expires?`Expires ${_t(t.expires)}`:"";return F`
          <div
            class="nws-banner ${i?"warning":"watch"}"
            @click=${()=>{this._expandedAlertIdx=this._expandedAlertIdx===e?null:e}}
          >
            <div class="nws-top">
              <span>🚨 ${t.event}</span>
              <span>${n} ${s?"▴":"▾"}</span>
            </div>
            ${s?F`
                  <div class="nws-desc">
                    <div>${t.headline}</div>
                    ${t.description?F`<div>${t.description}</div>`:V}
                    ${r?F`
                          <a
                            class="nws-link"
                            href=${r}
                            target="_blank"
                            rel="noopener noreferrer"
                            @click=${t=>t.stopPropagation()}
                          >
                            NWS Official Bulletin ↗
                          </a>
                        `:V}
                  </div>
                `:V}
          </div>
        `})}
    `:V}_renderLightningSection(t,e,i){if(!1===this._config.show_lightning)return V;const s=Math.max(0,Math.min(100,Number(t?.probability??0))),r=t?.risk_level||"none",n=Number(t?.strikes_in_watch??0),a=Number(t?.strikes_in_alert??0),o=t?.closest_km??null,l=t?.closest_direction||"",c=t?.trend||"none";if(i&&0===s&&0===n)return V;const d=s>=80?"#dc2626":s>=55?"#ea580c":s>=25?"#f59e0b":"#22c55e",p=a>0||s>=80?"lightning-box alert":n>0||s>=25?"lightning-box active":"lightning-box",h="increasing"===c?"↑ increasing":"decreasing"===c?"↓ decreasing":"steady"===c?"→ steady":"",u=null!=o?`${function(t,e,i=1){if(null==t||!Number.isFinite(Number(t)))return"—";const s="imperial"===e?Number(t)*mt:Number(t),r="imperial"===e?"mi":"km";return i<=0?`${Math.round(s)} ${r}`:`${s.toFixed(i)} ${r}`}(o,e)}${l?` ${l}`:""}`:"None nearby";return F`
      <div class=${p}>
        <div class="lightning-top">
          <span class="lightning-title">
            <span>⚡ Lightning</span>
            <span class="lightning-risk-pill risk-${r}">${r}</span>
          </span>
          <span class="lightning-title">${s}% probability</span>
        </div>
        <div class="lightning-bar-track" aria-hidden="true">
          <div
            class="lightning-bar-fill"
            style="width: ${s}%; background: ${d};"
          ></div>
        </div>
        <div class="lightning-stats">
          <span>
            <strong>Strikes:</strong>
            ${n>0?F`${n} in watch${a>0?F`<span class="lightning-alert-tag">${a} in alert</span>`:V}`:F`<span class="lightning-stat-muted">0 detected</span>`}
          </span>
          <span>
            <strong>Closest:</strong>
            <span class=${null===o?"lightning-stat-muted":""}>
              ${u}
            </span>
          </span>
          ${h?F`<span class="lightning-stat-muted">Trend: ${h}</span>`:V}
        </div>
      </div>
    `}render(){const t=this._findStatusEntity();if(!t)return F`
        <div class="card">
          <div class="header">
            <div class="brand-status">
              ${kt()}
              <div>
                <h2 class="status-title">Precip</h2>
                <div class="status-sub">Entity sensor.precip_status not found</div>
              </div>
            </div>
          </div>
        </div>
      `;const e=t.state||"clear",i=t.attributes||{},s=this._resolveUnitSystem(i),r=Math.max(0,Math.min(5,Number(i.severity??0))),n=i.severity_label||"None/Trace",a=Boolean(this._config.compact)&&!this.panelMode,o=(!1!==this._config.show_radar||this.panelMode)&&!a,l=(!1!==this._config.show_sources||this.panelMode)&&!a,c=Boolean(i.snoozed_until),d=i.hazards||[],p=i.motion_bearing,h=null!=p&&Number.isFinite(Number(p))?Number(p):null,u=vt(h,i.motion_speed_kmh,s,i.motion),g=i.ai,f=g&&!g.enabled?"AI disabled (deterministic mode)":g&&g.used&&g.model?`${g.model} · ${_t(g.analyzed_at)}`:"Deterministic radar analysis · AI idle";return F`
      <div class="card">
        <!-- 1. Header -->
        <div class="header">
          <div class="brand-status">
            ${kt()}
            <div>
              <h2 class="status-title">${this._statusBannerText(e,i)}</h2>
              <div class="status-sub">
                ${c?`Snoozed until ${_t(i.snoozed_until)}`:i.headline||"Radar monitoring active"}
              </div>
            </div>
          </div>
          <div class="header-right">
            <div class="unit-toggle" role="group" aria-label="Distance units">
              <button
                type="button"
                class="unit-btn ${"imperial"===s?"active":""}"
                @click=${()=>this._setUnitOverride("imperial")}
              >
                mi
              </button>
              <button
                type="button"
                class="unit-btn ${"metric"===s?"active":""}"
                @click=${()=>this._setUnitOverride("metric")}
              >
                km
              </button>
            </div>
            <span class="sev-pill sev-${r}">${r}/5 ${n}</span>
          </div>
        </div>

        <!-- 2. NWS Banner -->
        ${this._renderNwsBanner(i.nws_alerts||[])}

        <!-- 3. Radar Loop -->
        ${o?F`
              <precip-radar-loop
                .hass=${this.hass}
                .cameraEntityId=${i.camera_entity_id||"camera.precip"}
                .cacheBust=${i.last_update||t.last_updated||""}
              ></precip-radar-loop>
            `:V}

        <!-- 4. 2-Hour Timeline -->
        <precip-timeline-bar
          .timeline=${i.forecast_timeline||[]}
          .etaMinutes=${i.eta??null}
          .endTimeIso=${i.end_time??null}
        ></precip-timeline-bar>

        <!-- 5. Key Facts -->
        <div class="facts-grid">
          <div class="fact-tile">
            <span class="fact-label">${"raining"===e?"Est. End":"ETA"}</span>
            <span class="fact-val">
              ${"raining"===e?i.end_time?`~${_t(i.end_time)}`:"Ending soon":null!==i.eta&&void 0!==i.eta?`~${i.eta} min`:"None"}
            </span>
            <span class="fact-meta">
              ${i.end_time&&i.end_uncertainty_min?`±${i.end_uncertainty_min} min`:"Within alert radius"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Severity</span>
            <span class="fact-val">${r}/5 ${n}</span>
            <span class="fact-meta">
              ${i.trend?`Trend: ${i.trend}`:"Path peak"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Motion</span>
            <span class="fact-val">
              ${null!==h?F`
                    <span
                      class="compass-arrow"
                      style="transform: rotate(${h}deg)"
                      aria-hidden="true"
                      >↑</span
                    >
                  `:V}
              <span>${u}</span>
            </span>
            <span class="fact-meta">
              ${null!==h?`Bearing ${Math.round(h)}°`:"No translation"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Confidence</span>
            <span class="fact-val">${i.confidence??0}%</span>
            <span class="fact-meta">
              ${(i.providers||[]).filter(t=>"online"===t.status).length}
              sources online
            </span>
          </div>
        </div>

        <!-- 5b. Lightning Strikes Tracking & Probability -->
        ${this._renderLightningSection(i.lightning,s,a)}

        ${d.length>0?F`
              <div class="hazards-row">
                ${d.map(t=>{const e=wt[t]||{icon:"⚠️",label:t};return F`
                    <span class="hazard-chip">${e.icon} ${e.label}</span>
                  `})}
              </div>
            `:V}

        <!-- 6. AI Summary -->
        ${a?V:F`
              <div class="ai-box">
                <div
                  class="ai-header"
                  @click=${()=>{this._aiExpanded=!this._aiExpanded}}
                >
                  <span>Forecast Summary · ${f}</span>
                  <span>${this._aiExpanded||this.panelMode?"▴":"▾"}</span>
                </div>
                ${this._aiExpanded||this.panelMode?F`
                      <div class="ai-headline">${i.headline||"All clear"}</div>
                      ${i.details?F`<div class="ai-details">${i.details}</div>`:V}
                    `:V}
              </div>
            `}

        <!-- 7. Sources Strip -->
        ${l?F`
              <precip-sources-strip
                .providers=${i.providers||[]}
              ></precip-sources-strip>
            `:V}

        <!-- 8. Footer -->
        <div class="footer">
          <span>
            Updated ${_t(i.last_update)} · next
            ${_t(i.next_update)}
          </span>
          <div class="btn-row">
            <button
              type="button"
              class="action-btn"
              ?disabled=${this._busy}
              @click=${this._handleRefresh}
            >
              ↻ Refresh
            </button>
            <button
              type="button"
              class="action-btn"
              ?disabled=${this._busy}
              @click=${()=>this._handleSnoozeToggle(c)}
            >
              ${c?"🔔 Unsnooze":"🔕 Snooze this storm"}
            </button>
          </div>
        </div>
      </div>
    `}};t([gt({attribute:!1})],At.prototype,"hass",void 0),t([gt({type:Boolean})],At.prototype,"panelMode",void 0),t([ft()],At.prototype,"_config",void 0),t([ft()],At.prototype,"_expandedAlertIdx",void 0),t([ft()],At.prototype,"_aiExpanded",void 0),t([ft()],At.prototype,"_busy",void 0),t([ft()],At.prototype,"_unitOverride",void 0),At=t([pt("precip-card")],At);let St=class extends ct{constructor(){super(...arguments),this.narrow=!1}static{this.styles=a`
    :host {
      display: block;
      min-height: 100vh;
      background: var(--primary-background-color, #f8fafc);
      color: var(--primary-text-color, #0f172a);
      box-sizing: border-box;
    }
    .topbar {
      display: flex;
      align-items: center;
      gap: 12px;
      height: 56px;
      padding: 0 16px;
      background: var(--app-header-background-color, var(--card-background-color, #ffffff));
      color: var(--app-header-text-color, var(--primary-text-color, #0f172a));
      border-bottom: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
    }
    .topbar h1 {
      font-size: 18px;
      font-weight: 600;
      margin: 0;
    }
    .menu-btn {
      background: transparent;
      border: none;
      color: inherit;
      font-size: 20px;
      cursor: pointer;
      padding: 6px;
      border-radius: 6px;
    }
    .panel-body {
      max-width: 920px;
      margin: 0 auto;
      padding: 16px;
    }
  `}_toggleSidebar(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}render(){return F`
      <div class="topbar">
        ${this.narrow?F`
              <button
                type="button"
                class="menu-btn"
                aria-label="Open sidebar"
                @click=${this._toggleSidebar}
              >
                ☰
              </button>
            `:V}
        <h1>Precip — Radar Nowcast</h1>
      </div>
      <div class="panel-body">
        <precip-card .hass=${this.hass} .panelMode=${!0}></precip-card>
      </div>
    `}};t([gt({attribute:!1})],St.prototype,"hass",void 0),t([gt({type:Boolean})],St.prototype,"narrow",void 0),St=t([pt("precip-panel")],St),window.customCards=window.customCards||[],window.customCards.some(t=>"precip-card"===t.type)||window.customCards.push({type:"precip-card",name:"Precip Radar Nowcast",description:"Multi-radar precipitation nowcast, ETA timeline, severity pill, and AI storm summary.",preview:!0,documentationURL:"https://github.com/jray222/precip"});export{At as PrecipCard,St as PrecipPanel};
