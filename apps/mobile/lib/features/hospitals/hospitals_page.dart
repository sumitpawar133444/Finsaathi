import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../api/models.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';

/// Network hospitals for [policyId], searched from the phone's rough location (or the city centre without one).
final hospitalSearchProvider = FutureProvider.autoDispose.family<HospitalSearch, String>((ref, policyId) async {
  final where = await ref.watch(locationSourceProvider).approximate();
  return ref.watch(apiProvider).networkHospitals(policyId, lat: where?.lat, lng: where?.lng);
});

/// Cashless navigator (spec §6.10).
class HospitalsPage extends ConsumerStatefulWidget {
  const HospitalsPage({super.key});

  @override
  ConsumerState<HospitalsPage> createState() => _HospitalsPageState();
}

class _HospitalsPageState extends ConsumerState<HospitalsPage> {
  String? _policyId;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.cashlessHospitals)),
      body: AsyncView<List<PolicySummary>>(
        value: ref.watch(policiesProvider),
        onRetry: () => ref.invalidate(policiesProvider),
        builder: (policies) {
          if (policies.isEmpty) {
            return Padding(padding: const EdgeInsets.all(SaathiSpace.l), child: Text(l10n.noPolicies));
          }
          final policyId = _policyId ?? policies.first.id;
          return ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              Wrap(
                spacing: SaathiSpace.s,
                children: [
                  for (final policy in policies)
                    ChoiceChip(
                      label: Text(policy.mine ? l10n.myPolicy : l10n.policyOf(policy.ownerLabel)),
                      selected: policy.id == policyId,
                      onSelected: (_) => setState(() => _policyId = policy.id),
                    ),
                ],
              ),
              const SizedBox(height: SaathiSpace.m),
              AsyncView<HospitalSearch>(
                value: ref.watch(hospitalSearchProvider(policyId)),
                onRetry: () => ref.invalidate(hospitalSearchProvider(policyId)),
                builder: (search) => Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      search.originCity == null ? l10n.nearYou : l10n.nearCityCentre(search.originCity!),
                      style: const TextStyle(color: SaathiColors.muted),
                    ),
                    Text(search.insurer, style: const TextStyle(fontWeight: FontWeight.w600)),
                    const SizedBox(height: SaathiSpace.s),
                    if (search.hospitals.isEmpty) Text(l10n.noHospitals),
                    for (final hospital in search.hospitals) HospitalCard(hospital: hospital),
                  ],
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class HospitalCard extends StatelessWidget {
  const HospitalCard({super.key, required this.hospital});

  final NetworkHospital hospital;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final (badge, color) = hospital.cashless
        ? (l10n.cashlessBadge, SaathiColors.green)
        : hospital.inNetwork
        ? (l10n.inNetworkPayClaim, SaathiColors.amber)
        : (l10n.notInNetwork, SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(hospital.name, style: const TextStyle(fontWeight: FontWeight.w700)),
            Text('${hospital.area} · ${l10n.kmAway(hospital.distanceKm.toStringAsFixed(1))}'),
            const SizedBox(height: SaathiSpace.xs),
            Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.xs,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Chip(
                  label: Text(badge),
                  side: BorderSide.none,
                  backgroundColor: color.withValues(alpha: 0.15),
                  labelStyle: TextStyle(color: color == SaathiColors.muted ? SaathiColors.navy : color),
                ),
                if (hospital.emergency24x7) Chip(label: Text(l10n.emergency247), side: BorderSide.none),
              ],
            ),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                onPressed: () => launchUrl(
                  Uri.https('www.google.com', '/maps/dir/', {
                    'api': '1',
                    'destination': '${hospital.lat},${hospital.lng}',
                  }),
                  mode: LaunchMode.externalApplication,
                ),
                icon: const Icon(Icons.directions),
                label: Text(l10n.directions),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
