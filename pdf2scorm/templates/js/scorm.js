(function () {
  "use strict";

  function findApi(win) {
    var current = win;
    for (var depth = 0; depth < 20 && current; depth += 1) {
      try {
        if (current.API) {
          return current.API;
        }
        if (current.parent === current) {
          break;
        }
        current = current.parent;
      } catch (error) {
        break;
      }
    }
    try {
      if (win.opener && win.opener.API) {
        return win.opener.API;
      }
    } catch (error) {
      return null;
    }
    return null;
  }

  function storageKey() {
    var config = window.PDF2SCORM_CONFIG || {};
    return "scorm_flipbook_" + (config.documentId || "document");
  }

  function safeJsonParse(value) {
    if (!value) {
      return null;
    }
    try {
      return JSON.parse(value);
    } catch (error) {
      return null;
    }
  }

  var ScormStore = {
    api: null,
    initialized: false,
    completed: false,

    initialize: function () {
      this.api = findApi(window);
      if (!this.api) {
        return false;
      }
      var ok = this.api.LMSInitialize("");
      this.initialized = ok === true || ok === "true";
      if (this.initialized) {
        var status = this.api.LMSGetValue("cmi.core.lesson_status");
        if (!status || status === "not attempted") {
          this.api.LMSSetValue("cmi.core.lesson_status", "incomplete");
        }
        this.api.LMSSetValue("cmi.core.score.min", "0");
        this.api.LMSSetValue("cmi.core.score.max", "100");
      }
      return this.initialized;
    },

    load: function () {
      if (this.initialized && this.api) {
        var location = parseInt(this.api.LMSGetValue("cmi.core.lesson_location"), 10);
        var suspend = safeJsonParse(this.api.LMSGetValue("cmi.suspend_data"));
        var status = this.api.LMSGetValue("cmi.core.lesson_status");
        if (status === "completed") {
          this.completed = true;
        }
        return Object.assign(
          {},
          suspend || {},
          Number.isFinite(location) && location > 0 ? { page: location } : {},
          this.completed ? { completed: true } : {}
        );
      }
      return safeJsonParse(localStorage.getItem(storageKey())) || {};
    },

    save: function (state) {
      var payload = {
        page: state.page,
        highest: state.highest,
        viewMode: state.viewMode,
        viewModeUserSet: state.viewModeUserSet,
        zoom: state.zoom,
        completed: state.completed
      };
      var progress = Math.round((state.highest / state.totalPages) * 100);
      var threshold = (window.PDF2SCORM_CONFIG || {}).completionThreshold || 90;
      if (progress >= threshold || this.completed || payload.completed) {
        payload.completed = true;
        this.completed = true;
      }

      if (this.initialized && this.api) {
        this.api.LMSSetValue("cmi.core.lesson_location", String(payload.page));
        this.api.LMSSetValue("cmi.suspend_data", JSON.stringify(payload));
        this.api.LMSSetValue("cmi.core.score.raw", String(progress));
        this.api.LMSSetValue("cmi.core.score.min", "0");
        this.api.LMSSetValue("cmi.core.score.max", "100");
        this.api.LMSSetValue("cmi.core.lesson_status", payload.completed ? "completed" : "incomplete");
      } else {
        localStorage.setItem(storageKey(), JSON.stringify(payload));
      }
      return payload;
    },

    commit: function () {
      if (this.initialized && this.api) {
        this.api.LMSCommit("");
      }
    },

    finish: function () {
      if (this.initialized && this.api) {
        this.api.LMSCommit("");
        this.api.LMSFinish("");
        this.initialized = false;
      }
    }
  };

  window.ScormStore = ScormStore;
})();
