import time
import random
import threading
import logging
from typing import List, Callable, Optional, Any, Protocol
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod


class EventArgs:
    """イベント引数の基底クラス"""
    pass


@dataclass
class DeliveryEventArgs(EventArgs):
    """配達関連のイベント引数"""
    recipe: Optional['RecipeSO'] = None
    plate_contents: List['KitchenObjectSO'] = field(default_factory=list)
    success: bool = False
    message: str = ""


class DeliveryManagerError(Exception):
    """DeliveryManager関連のエラー"""
    pass


class Event:
    """C#のeventに相当するクラス"""
    
    def __init__(self):
        self._handlers: List[Callable] = []
    
    def add_handler(self, handler: Callable):
        """イベントハンドラーを追加"""
        if handler not in self._handlers:
            self._handlers.append(handler)
    
    def remove_handler(self, handler: Callable):
        """イベントハンドラーを削除"""
        if handler in self._handlers:
            self._handlers.remove(handler)
    
    def invoke(self, sender, args: EventArgs = None):
        """イベントを発火"""
        for handler in self._handlers:
            handler(sender, args or EventArgs())


@dataclass
class KitchenObjectSO:
    """キッチンオブジェクトのデータクラス"""
    name: str
    object_id: int


@dataclass
class RecipeSO:
    """レシピのデータクラス"""
    name: str
    kitchen_object_so_list: List[KitchenObjectSO] = field(default_factory=list)


@dataclass
class RecipeListSO:
    """レシピリストのデータクラス"""
    recipe_so_list: List[RecipeSO] = field(default_factory=list)


class PlateKitchenObject:
    """皿のキッチンオブジェクト"""
    
    def __init__(self):
        self._kitchen_object_so_list: List[KitchenObjectSO] = []
    
    def add_kitchen_object(self, kitchen_object: KitchenObjectSO):
        """キッチンオブジェクトを追加"""
        self._kitchen_object_so_list.append(kitchen_object)
    
    def get_kitchen_object_so_list(self) -> List[KitchenObjectSO]:
        """キッチンオブジェクトリストを取得"""
        return self._kitchen_object_so_list.copy()


class KitchenGameManager:
    """キッチンゲームマネージャー（Singleton）"""
    
    _instance: Optional['KitchenGameManager'] = None
    
    def __init__(self):
        self._is_game_playing = False
    
    @classmethod
    def get_instance(cls) -> 'KitchenGameManager':
        """Singletonインスタンスを取得"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def is_game_playing(self) -> bool:
        """ゲームが進行中かどうか"""
        return self._is_game_playing
    
    def start_game(self):
        """ゲーム開始"""
        self._is_game_playing = True
    
    def stop_game(self):
        """ゲーム停止"""
        self._is_game_playing = False


class DeliveryManager:
    """配達管理クラス（Python版）"""
    
    _instance: Optional['DeliveryManager'] = None
    _lock = threading.Lock()
    
    def __init__(self, recipe_list_so: RecipeListSO):
        # 入力検証
        if not recipe_list_so:
            raise DeliveryManagerError("recipe_list_so cannot be None")
        if not recipe_list_so.recipe_so_list:
            raise DeliveryManagerError("recipe_list_so.recipe_so_list cannot be empty")
        
        # ログ設定
        self._logger = logging.getLogger(self.__class__.__name__)
        self._setup_logging()
        
        # イベント定義
        self.on_recipe_spawned = Event()
        self.on_recipe_completed = Event()
        self.on_recipe_success = Event()
        self.on_recipe_failed = Event()
        
        # プライベート変数
        self._recipe_list_so = recipe_list_so
        self._waiting_recipe_so_list: List[RecipeSO] = []
        self._spawn_recipe_timer = 0.0
        self._spawn_recipe_timer_max = 4.0
        self._waiting_recipes_max = 4
        self._successful_recipes_amount = 0
        self._last_update_time = time.time()
        
        self._logger.info("DeliveryManager initialized successfully")
    
    def _setup_logging(self) -> None:
        """ログ設定"""
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.INFO)
    
    @classmethod
    def get_instance(cls, recipe_list_so: RecipeListSO = None) -> 'DeliveryManager':
        """スレッドセーフなSingletonインスタンスを取得"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    if recipe_list_so is None:
                        raise ValueError("初回作成時にはrecipe_list_soが必要です")
                    cls._instance = cls(recipe_list_so)
        return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """テスト用：インスタンスをリセット"""
        with cls._lock:
            cls._instance = None
    
    def update(self):
        """フレーム更新処理（UnityのUpdate相当）"""
        try:
            current_time = time.time()
            delta_time = current_time - self._last_update_time
            self._last_update_time = current_time
            
            self._spawn_recipe_timer -= delta_time
            
            if self._spawn_recipe_timer <= 0.0:
                self._spawn_recipe_timer = self._spawn_recipe_timer_max
                
                kitchen_game_manager = KitchenGameManager.get_instance()
                if (kitchen_game_manager.is_game_playing() and 
                    len(self._waiting_recipe_so_list) < self._waiting_recipes_max):
                    
                    # ランダムにレシピを選択
                    waiting_recipe_so = random.choice(self._recipe_list_so.recipe_so_list)
                    self._waiting_recipe_so_list.append(waiting_recipe_so)
                    
                    self._logger.info(f"New recipe spawned: {waiting_recipe_so.name}")
                    
                    # イベント発火
                    args = DeliveryEventArgs(
                        recipe=waiting_recipe_so,
                        success=True,
                        message=f"Recipe spawned: {waiting_recipe_so.name}"
                    )
                    self.on_recipe_spawned.invoke(self, args)
                    
        except Exception as e:
            self._logger.error(f"Error in update: {e}", exc_info=True)
            raise DeliveryManagerError(f"Update failed: {e}") from e
    
    def deliver_recipe(self, plate_kitchen_object: PlateKitchenObject) -> bool:
        """レシピの材料と皿の材料が一致しているかどうかを確認する（改善版）"""
        try:
            if not plate_kitchen_object:
                self._logger.warning("Delivery failed: plate_kitchen_object is None")
                args = DeliveryEventArgs(success=False, message="Invalid plate object")
                self.on_recipe_failed.invoke(self, args)
                return False
            
            plate_ingredients = plate_kitchen_object.get_kitchen_object_so_list()
            self._logger.debug(f"Attempting delivery with {len(plate_ingredients)} ingredients")
            
            # セットベースの高速比較
            plate_ingredient_set = {(obj.name, obj.object_id) for obj in plate_ingredients}
            
            for i, waiting_recipe_so in enumerate(self._waiting_recipe_so_list):
                recipe_ingredient_set = {
                    (obj.name, obj.object_id) for obj in waiting_recipe_so.kitchen_object_so_list
                }
                
                # セット比較で一致判定（O(1)の平均時間）
                if plate_ingredient_set == recipe_ingredient_set:
                    self._successful_recipes_amount += 1
                    self._waiting_recipe_so_list.pop(i)
                    
                    self._logger.info(f"Delivery successful: {waiting_recipe_so.name}")
                    
                    # 成功イベント発火
                    success_args = DeliveryEventArgs(
                        recipe=waiting_recipe_so,
                        plate_contents=plate_ingredients,
                        success=True,
                        message=f"Delivery successful: {waiting_recipe_so.name}"
                    )
                    self.on_recipe_completed.invoke(self, success_args)
                    self.on_recipe_success.invoke(self, success_args)
                    return True
            
            # 一致するレシピが見つからなかった場合
            ingredient_names = [obj.name for obj in plate_ingredients]
            self._logger.warning(f"Delivery failed: no matching recipe for {ingredient_names}")
            
            failed_args = DeliveryEventArgs(
                plate_contents=plate_ingredients,
                success=False,
                message=f"No matching recipe for: {ingredient_names}"
            )
            self.on_recipe_failed.invoke(self, failed_args)
            return False
            
        except Exception as e:
            self._logger.error(f"Error in deliver_recipe: {e}", exc_info=True)
            error_args = DeliveryEventArgs(success=False, message=f"System error: {str(e)}")
            self.on_recipe_failed.invoke(self, error_args)
            raise DeliveryManagerError(f"Delivery failed: {e}") from e
    
    def get_waiting_recipe_so_list(self) -> List[RecipeSO]:
        """待機中のレシピリストを取得"""
        return self._waiting_recipe_so_list.copy()
    
    def get_successful_recipes_amount(self) -> int:
        """成功したレシピ数を取得"""
        return self._successful_recipes_amount
    
    def get_recipe_statistics(self) -> dict:
        """レシピの統計情報を取得"""
        return {
            "waiting_recipes": len(self._waiting_recipe_so_list),
            "successful_recipes": self._successful_recipes_amount,
            "total_available_recipes": len(self._recipe_list_so.recipe_so_list),
            "max_waiting_recipes": self._waiting_recipes_max
        }


# 使用例
if __name__ == "__main__":
    # ログ設定
    logging.basicConfig(level=logging.INFO)
    
    # サンプルデータ作成
    tomato = KitchenObjectSO("Tomato", 1)
    lettuce = KitchenObjectSO("Lettuce", 2)
    bread = KitchenObjectSO("Bread", 3)
    
    # サンプルレシピ
    sandwich_recipe = RecipeSO("Sandwich", [bread, lettuce, tomato])
    salad_recipe = RecipeSO("Salad", [lettuce, tomato])
    
    recipe_list = RecipeListSO([sandwich_recipe, salad_recipe])
    
    # ゲームマネージャーとデリバリーマネージャーを初期化
    game_manager = KitchenGameManager.get_instance()
    game_manager.start_game()
    
    delivery_manager = DeliveryManager.get_instance(recipe_list)
    
    # 改善されたイベントハンドラーの設定
    def on_recipe_spawned(sender, args: DeliveryEventArgs):
        print(f"✨ {args.message}")
    
    def on_recipe_success(sender, args: DeliveryEventArgs):
        print(f"🎉 {args.message}")
    
    def on_recipe_failed(sender, args: DeliveryEventArgs):
        print(f"❌ {args.message}")
    
    delivery_manager.on_recipe_spawned.add_handler(on_recipe_spawned)
    delivery_manager.on_recipe_success.add_handler(on_recipe_success)
    delivery_manager.on_recipe_failed.add_handler(on_recipe_failed)
    
    # サンプル実行
    print("🍳 ゲーム開始...")
    
    # 5秒間更新処理を実行
    start_time = time.time()
    while time.time() - start_time < 5:
        delivery_manager.update()
        time.sleep(0.1)  # 100ms間隔で更新
    
    # 統計情報を表示
    stats = delivery_manager.get_recipe_statistics()
    print(f"\n📊 統計情報:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # サンプル配達テスト
    plate = PlateKitchenObject()
    plate.add_kitchen_object(bread)
    plate.add_kitchen_object(lettuce)
    plate.add_kitchen_object(tomato)
    
    print("\n🥪 サンドイッチを配達...")
    success = delivery_manager.deliver_recipe(plate)
    print(f"配達結果: {'成功' if success else '失敗'}")
    
    # 最終統計
    final_stats = delivery_manager.get_recipe_statistics()
    print(f"\n📈 最終統計: 成功したレシピ数 = {final_stats['successful_recipes']}")