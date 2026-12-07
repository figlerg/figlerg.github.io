# frozen_string_literal: true

# Checks at build time whether each DOI in the bibliography is registered,
# using the public doi.org handle API, and exposes the unregistered ones as
#
#   site.data["doi_unregistered"]["10.1109/tcad.2026.3728141"] => true
#
# _layouts/bib.liquid then hides DOI links for those entries, and
# _includes/doi_link.liquid renders plain text instead of a dead link.
# Only an explicit "not found" from doi.org hides a link; on network errors
# every DOI is treated as fine. The weekly rebuild picks up new registrations.

require "json"
require "net/http"
require "uri"

module DoiCheck
  class Generator < Jekyll::Generator
    safe true
    priority :highest

    def generate(site)
      dois = collect_dois(site)
      site.data["doi_unregistered"] = dois.select { |doi| unregistered?(doi) }.to_h { |doi| [doi, true] }
      missing = site.data["doi_unregistered"].keys
      Jekyll.logger.info "DOI check:", missing.empty? ? "all #{dois.size} DOIs registered" : "not registered yet: #{missing.join(', ')}"
    end

    private

    def collect_dois(site)
      scholar = site.config["scholar"] || {}
      source = scholar["source"] || "/_bibliography/"
      Array(scholar["bibliography"] || "references.bib").flat_map do |name|
        path = File.join(site.source, source, name)
        next [] unless File.exist?(path)

        File.read(path, encoding: "UTF-8")
            .scan(/^\s*doi\s*=\s*[{"]\s*([^}"\s]+)\s*[}"]/i)
            .flatten.map(&:downcase)
            .select { |doi| doi.match?(%r{\A10\.\d{4,9}/\S+\z}) && !doi.include?("...") }
      end.uniq
    end

    # true only if doi.org explicitly says the handle does not exist.
    def unregistered?(doi)
      uri = URI("https://doi.org/api/handles/#{doi}")
      proxy = uri.find_proxy # Net::HTTP's :ENV lookup ignores https_proxy
      args = [uri.host, uri.port]
      args += [proxy.host, proxy.port, proxy.user, proxy.password] if proxy

      response = Net::HTTP.start(*args, use_ssl: true, open_timeout: 10, read_timeout: 15) do |http|
        http.request(Net::HTTP::Get.new(uri, "User-Agent" => "jekyll-doi-check"))
      end
      return true if response.is_a?(Net::HTTPNotFound)
      return false unless response.is_a?(Net::HTTPSuccess)

      JSON.parse(response.body)["responseCode"] == 100
    rescue StandardError => e
      Jekyll.logger.warn "DOI check:", "#{doi}: #{e.class} (assuming registered)"
      false
    end
  end
end
