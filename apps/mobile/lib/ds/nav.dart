import 'package:flutter/material.dart';

import '../theme/tokens.dart';
import 'icons.dart';

class TabItem {
  const TabItem({required this.label, required this.icon, this.count = 0});

  final String label;
  final String icon;

  /// Unread count shown as a red badge; 0 hides it.
  final int count;
}

/// TabBar (§9, §10): Home, Alerts, Family, Money back. The current tab is ink, the others slate-2.
class SaathiTabBar extends StatelessWidget {
  const SaathiTabBar({super.key, required this.items, required this.currentIndex, required this.onSelect});

  final List<TabItem> items;
  final int currentIndex;
  final ValueChanged<int> onSelect;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.92),
        border: const Border(top: BorderSide(color: SaathiColors.mist)),
      ),
      child: SafeArea(
        top: false,
        child: SizedBox(
          height: 62,
          child: Row(
            children: [
              for (final (index, item) in items.indexed)
                Expanded(
                  child: _Tab(item: item, selected: index == currentIndex, onTap: () => onSelect(index)),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Tab extends StatelessWidget {
  const _Tab({required this.item, required this.selected, required this.onTap});

  final TabItem item;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final colour = selected ? SaathiColors.ink : SaathiColors.slate2;
    return Semantics(
      selected: selected,
      button: true,
      label: item.count > 0 ? '${item.label}, ${item.count}' : item.label,
      excludeSemantics: true,
      child: InkResponse(
        onTap: onTap,
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Stack(
              clipBehavior: Clip.none,
              children: [
                SaathiIcon(item.icon, color: colour),
                if (item.count > 0)
                  Positioned(
                    top: -6,
                    right: -12,
                    child: Container(
                      constraints: const BoxConstraints(minWidth: 16),
                      height: 16,
                      padding: const EdgeInsets.symmetric(horizontal: 4),
                      decoration: BoxDecoration(color: SaathiColors.red, borderRadius: BorderRadius.circular(8)),
                      alignment: Alignment.center,
                      child: Text(
                        '${item.count}',
                        style: const TextStyle(
                          fontFamily: SaathiType.ui,
                          fontSize: 10,
                          color: Colors.white,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              item.label,
              style: SaathiType.caption.copyWith(fontSize: 11.5, fontWeight: FontWeight.w600, color: colour),
            ),
          ],
        ),
      ),
    );
  }
}
